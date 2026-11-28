package com.trustshield;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import static org.junit.jupiter.api.Assertions.*;

class JwtSecurityTest {
    @Test void rejectsExpiredWrongAudienceAndWrongKey() {
        var config=new SecurityConfig();
        var key=config.jwtKey("ab".repeat(32));
        var encoder=config.jwtEncoder(key);
        var decoder=config.jwtDecoder(key);
        Instant now=Instant.now();
        java.util.function.BiFunction<String,Instant,String> token=(aud,expiry)->encoder.encode(JwtEncoderParameters.from(
            JwsHeader.with(MacAlgorithm.HS256).build(),
            JwtClaimsSet.builder().issuer(SecurityConfig.ISSUER).subject("test").audience(List.of(aud))
                .issuedAt(now.minusSeconds(120)).expiresAt(expiry).claim("typ","access").build())).getTokenValue();
        String valid=token.apply(SecurityConfig.AUDIENCE,now.plusSeconds(60));
        assertEquals("test",decoder.decode(valid).getSubject());
        assertThrows(JwtException.class,()->decoder.decode(token.apply(SecurityConfig.AUDIENCE,now.minusSeconds(10))));
        assertThrows(JwtException.class,()->decoder.decode(token.apply("wrong",now.plusSeconds(60))));
        assertThrows(JwtException.class,()->config.jwtDecoder(config.jwtKey("cd".repeat(32))).decode(valid));
    }
}
