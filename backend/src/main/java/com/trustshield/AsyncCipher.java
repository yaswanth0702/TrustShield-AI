package com.trustshield;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.HexFormat;
import java.util.UUID;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class AsyncCipher {
    private final SecretKeySpec key;
    private final SecureRandom random=new SecureRandom();
    public AsyncCipher(@Value("${ASYNC_INPUT_KEY}") String secret){
        if(!secret.matches("[0-9a-fA-F]{64}"))throw new IllegalArgumentException("Invalid ASYNC_INPUT_KEY");
        key=new SecretKeySpec(HexFormat.of().parseHex(secret),"AES");
    }
    private byte[] aad(UUID id,UUID owner,String kind){
        return (id+":"+owner+":"+kind).getBytes(StandardCharsets.UTF_8);
    }
    public byte[] encrypt(UUID id,UUID owner,String kind,String text){
        return encryptBytes(id,owner,kind,text.getBytes(StandardCharsets.UTF_8));
    }
    public byte[] encryptBytes(UUID id,UUID owner,String kind,byte[] plaintext){
        try{
            byte[] iv=new byte[12];random.nextBytes(iv);
            var cipher=Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,key,new GCMParameterSpec(128,iv));
            cipher.updateAAD(aad(id,owner,kind));
            byte[] data=cipher.doFinal(plaintext);
            return ByteBuffer.allocate(12+data.length).put(iv).put(data).array();
        }catch(java.security.GeneralSecurityException ex){throw new IllegalStateException("Encryption failed",ex);}
    }
    public String decrypt(UUID id,UUID owner,String kind,byte[] value){
        return new String(decryptBytes(id,owner,kind,value),StandardCharsets.UTF_8);
    }
    public byte[] decryptBytes(UUID id,UUID owner,String kind,byte[] value){
        try{
            var buf=ByteBuffer.wrap(value);byte[] iv=new byte[12];buf.get(iv);
            byte[] data=new byte[buf.remaining()];buf.get(data);
            var cipher=Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,key,new GCMParameterSpec(128,iv));
            cipher.updateAAD(aad(id,owner,kind));
            return cipher.doFinal(data);
        }catch(java.security.GeneralSecurityException|RuntimeException ex){throw new IllegalArgumentException("Encrypted input unavailable");}
    }
}
