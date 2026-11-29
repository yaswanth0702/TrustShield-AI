package com.trustshield;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.stereotype.Component;
import org.springframework.http.HttpStatus;

@Component
public class AccountMail {
    private final JavaMailSender sender;
    private final boolean enabled;
    private final String from;
    public AccountMail(JavaMailSender sender,@Value("${trustshield.mail.enabled:false}") boolean enabled,
                       @Value("${trustshield.mail.from}") String from) {
        this.sender=sender;this.enabled=enabled;this.from=from;
    }
    public boolean enabled(){return enabled;}
    public void requireEnabled(){
        if(!enabled)throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"EMAIL_NOT_CONFIGURED");
    }
    public void send(String email,String purpose,String code){
        var message=new SimpleMailMessage();
        message.setFrom(from);message.setTo(email);
        message.setSubject("TrustShield "+("VERIFY".equals(purpose)?"email verification":"password reset"));
        message.setText("Your TrustShield code is "+code+". It expires in 10 minutes. Do not share it. Ignore this message if you did not request it.");
        sender.send(message);
    }
}
