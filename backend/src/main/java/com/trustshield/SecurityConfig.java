package com.trustshield;

import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.dao.DataAccessException;
import org.springframework.security.authentication.AuthenticationServiceException;
import jakarta.servlet.DispatcherType;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import javax.crypto.spec.SecretKeySpec;
import com.nimbusds.jose.jwk.source.ImmutableSecret;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {
    static final String ISSUER = "trustshield-local";
    static final String AUDIENCE = "trustshield-api";

    @Bean PasswordEncoder passwordEncoder() { return new BCryptPasswordEncoder(12); }

    @Bean SecretKeySpec jwtKey(@Value("${AUTH_JWT_SECRET}") String secret) {
        if (!secret.matches("[0-9a-fA-F]{64}"))
            throw new IllegalArgumentException("AUTH_JWT_SECRET must be 32 random bytes in hex");
        return new SecretKeySpec(HexFormat.of().parseHex(secret), "HmacSHA256");
    }

    @Bean JwtEncoder jwtEncoder(SecretKeySpec key) {
        return new NimbusJwtEncoder(new ImmutableSecret<>(key));
    }

    @Bean JwtDecoder jwtDecoder(SecretKeySpec key) {
        var decoder = NimbusJwtDecoder.withSecretKey(key).macAlgorithm(MacAlgorithm.HS256).build();
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            new JwtTimestampValidator(Duration.ZERO),
            new JwtIssuerValidator(ISSUER),
            jwt -> jwt.getExpiresAt() != null && jwt.getIssuedAt() != null
                && jwt.getAudience() != null && jwt.getAudience().contains(AUDIENCE)
                && "access".equals(jwt.getClaimAsString("typ"))
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error("invalid_token"))));
        return decoder;
    }

    @Bean SecurityFilterChain security(HttpSecurity http, JwtDecoder decoder, AuthRepository repository, ObjectMapper mapper) throws Exception {
        var entryPoint = (org.springframework.security.web.AuthenticationEntryPoint) (req,res,ex) -> {
            int status=ex instanceof AuthenticationServiceException?503:401;
            if(status==401)res.setHeader("WWW-Authenticate","Bearer");
            res.setStatus(status);res.setContentType("application/problem+json");
            mapper.writeValue(res.getOutputStream(),ApiErrors.problem(status,status==503?"DATABASE_UNAVAILABLE":"UNAUTHORIZED",req));
        };
        var denied = (org.springframework.security.web.access.AccessDeniedHandler) (req,res,ex) -> {
            res.setStatus(403);res.setContentType("application/problem+json");
            mapper.writeValue(res.getOutputStream(),ApiErrors.problem(403,"FORBIDDEN",req));
        };
        return http
            // No cookie authentication; all protected requests require an explicit bearer token.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                .requestMatchers(HttpMethod.GET,"/actuator/health","/api/docs/openapi.yaml","/api/auth/options").permitAll()
                .requestMatchers(HttpMethod.POST,"/api/auth/register","/api/auth/login","/api/auth/refresh","/api/auth/code","/api/auth/verify","/api/auth/reset").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .requestMatchers("/api/analyst/**").hasAnyRole("ANALYST","ADMIN")
                .requestMatchers("/api/scans","/api/scans/**","/api/jobs","/api/jobs/**","/api/graph","/api/graph/**","/api/media/inspect","/api/media/jobs","/api/media/jobs/**","/api/auth/me","/api/auth/logout").authenticated()
                .anyRequest().denyAll())
            .exceptionHandling(e -> e.authenticationEntryPoint(entryPoint).accessDeniedHandler(denied))
            .oauth2ResourceServer(o -> o.authenticationEntryPoint(entryPoint).accessDeniedHandler(denied).jwt(j -> j.decoder(decoder).jwtAuthenticationConverter(jwt -> {
                UUID user, session;
                try {
                    user = UUID.fromString(jwt.getSubject());
                    session = UUID.fromString(jwt.getClaimAsString("sid"));
                } catch (RuntimeException ex) {
                    throw new OAuth2AuthenticationException(new OAuth2Error("invalid_token"));
                }
                AuthRepository.Account account;
                try {
                    account=repository.activeSession(user,session).orElseThrow(
                        () -> new OAuth2AuthenticationException(new OAuth2Error("invalid_token")));
                } catch(DataAccessException ex) {
                    throw new AuthenticationServiceException("Session store unavailable",ex);
                }
                // Role comes from current database state, never from user input or stale JWT claims.
                return new JwtAuthenticationToken(jwt,List.of(new SimpleGrantedAuthority("ROLE_"+account.role())),user.toString());
            })))
            .build();
    }
}
