package com.trustshield;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.security.SecureRandom;
import java.util.Locale;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.mail.MailException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auth")
public class AccountCodeController {
    private final AccountMail mail;
    private final AuthRepository accounts;
    private final AccountCodeRepository codes;
    private final AuthRateLimiter limiter;
    private final IdempotencyFingerprint fingerprint;
    private final PasswordEncoder passwords;
    private final SecureRandom random=new SecureRandom();

    public AccountCodeController(AccountMail mail,AuthRepository accounts,AccountCodeRepository codes,
        AuthRateLimiter limiter,IdempotencyFingerprint fingerprint,PasswordEncoder passwords){
        this.mail=mail;this.accounts=accounts;this.codes=codes;this.limiter=limiter;this.fingerprint=fingerprint;this.passwords=passwords;
    }
    record Issue(@NotBlank @Email @Size(max=320) String email,@NotNull @Pattern(regexp="VERIFY|RESET") String purpose){}
    record Verify(@NotBlank @Email @Size(max=320) String email,@NotNull @Pattern(regexp="[0-9]{8}") String code,
                  @NotNull @Size(max=72) String password){}
    record Reset(@NotBlank @Email @Size(max=320) String email,@NotNull @Pattern(regexp="[0-9]{8}") String code,
                 @NotNull @Size(max=72) String password){}
    @GetMapping("/options")
    public Map<String,Boolean> options(){return Map.of("emailEnabled",mail.enabled(),"googleEnabled",false);}
    private String hash(String purpose,java.util.UUID user,String code){
        return fingerprint.digest("account-code:"+purpose,user+":"+code);
    }
    @PostMapping("/code")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Map<String,String> issue(@Valid @RequestBody Issue request){
        mail.requireEnabled();
        String email=AuthService.normalizeEmail(request.email());
        limiter.check("code",email,3,30);
        var account=accounts.accountByEmail(email);
        if(account.isPresent()){
            var a=account.get();
            if("ACTIVE".equals(a.status()) && a.passwordHash()!=null &&
               (!"VERIFY".equals(request.purpose())||!a.emailVerified())){
                String code=String.format(Locale.ROOT,"%08d",random.nextInt(100_000_000));
                if(codes.issue(a.id(),request.purpose(),hash(request.purpose(),a.id(),code))){
                    try{mail.send(email,request.purpose(),code);}
                    catch(MailException ex){/* Generic response; never log recipient or code. */}
                }
            }
        }
        return Map.of("status","If eligible, a code will be sent.");
    }
    @PostMapping("/verify")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void verify(@Valid @RequestBody Verify request){
        mail.requireEnabled();
        String email=AuthService.normalizeEmail(request.email());
        limiter.check("consume",email,8,60);
        var a=accounts.accountByEmail(email).orElseThrow(AccountCodeController::invalid);
        if(!"ACTIVE".equals(a.status())||a.passwordHash()==null||!AuthService.validPassword(request.password())
           ||!passwords.matches(request.password(),a.passwordHash())||
           !codes.consume(a.id(),"VERIFY",hash("VERIFY",a.id(),request.code()),null,a.passwordHash()))throw invalid();
    }
    @PostMapping("/reset")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void reset(@Valid @RequestBody Reset request){
        mail.requireEnabled();
        String email=AuthService.normalizeEmail(request.email());
        limiter.check("consume",email,8,60);
        if(!AuthService.validPassword(request.password()))throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_PASSWORD");
        var a=accounts.accountByEmail(email).orElseThrow(AccountCodeController::invalid);
        if(!"ACTIVE".equals(a.status())||a.passwordHash()==null||
           !codes.consume(a.id(),"RESET",hash("RESET",a.id(),request.code()),passwords.encode(request.password()),null))throw invalid();
    }
    private static ApiException invalid(){return new ApiException(HttpStatus.BAD_REQUEST,"INVALID_OR_EXPIRED_CODE");}
}
