package com.trustshield;

import java.time.Duration;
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

    @Bean SecurityFilterChain security(HttpSecurity http, JwtDecoder decoder, AuthRepository repository) throws Exception {
        return http
            // No cookie authentication; all protected requests require an explicit bearer token.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                .requestMatchers(HttpMethod.GET,"/actuator/health").permitAll()
                .requestMatchers(HttpMethod.POST,"/api/auth/register","/api/auth/login","/api/auth/refresh").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .requestMatchers("/api/analyst/**").hasAnyRole("ANALYST","ADMIN")
                .requestMatchers("/api/scans","/api/scans/**","/api/auth/me","/api/auth/logout").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(o -> o.jwt(j -> j.decoder(decoder).jwtAuthenticationConverter(jwt -> {
                UUID user, session;
                try {
                    user = UUID.fromString(jwt.getSubject());
                    session = UUID.fromString(jwt.getClaimAsString("sid"));
                } catch (RuntimeException ex) {
                    throw new OAuth2AuthenticationException(new OAuth2Error("invalid_token"));
                }
                var account = repository.activeSession(user,session).orElseThrow(
                    () -> new OAuth2AuthenticationException(new OAuth2Error("invalid_token")));
                // Role comes from current database state, never from user input or stale JWT claims.
                return new JwtAuthenticationToken(jwt,List.of(new SimpleGrantedAuthority("ROLE_"+account.role())),user.toString());
            })))
            .build();
    }
}
