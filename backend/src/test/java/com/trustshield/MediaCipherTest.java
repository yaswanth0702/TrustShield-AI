package com.trustshield;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MediaCipherTest {
    @Test void binaryRoundTripAndBinding(){
        var c=new AsyncCipher("ab".repeat(32));var id=UUID.randomUUID();var owner=UUID.randomUUID();
        byte[] bytes=new byte[8*1024*1024];new Random(123).nextBytes(bytes);
        byte[] encrypted=c.encryptBytes(id,owner,"MEDIA",bytes);
        assertEquals(bytes.length+28,encrypted.length);
        assertArrayEquals(bytes,c.decryptBytes(id,owner,"MEDIA",encrypted));
        assertFalse(Arrays.equals(encrypted,c.encryptBytes(id,owner,"MEDIA",bytes)));
        assertThrows(IllegalArgumentException.class,()->c.decryptBytes(id,UUID.randomUUID(),"MEDIA",encrypted));
        assertThrows(IllegalArgumentException.class,()->c.decryptBytes(id,owner,"TEXT",encrypted));
        encrypted[encrypted.length-1]^=1;
        assertThrows(IllegalArgumentException.class,()->c.decryptBytes(id,owner,"MEDIA",encrypted));
        String original="Unicode testé";
        assertEquals(original,c.decrypt(id,owner,"TEXT",c.encrypt(id,owner,"TEXT",original)));
    }
}
