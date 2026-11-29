package com.trustshield;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AsyncCipherTest {
    @Test void encryptedInputRoundTripAndTampering(){
        var cipher=new AsyncCipher("ab".repeat(32));
        UUID id=UUID.randomUUID(),owner=UUID.randomUUID();
        String text="test message ☀";
        byte[] one=cipher.encrypt(id,owner,"TEXT",text);
        byte[] two=cipher.encrypt(id,owner,"TEXT",text);
        assertFalse(java.util.Arrays.equals(one,two));
        assertEquals(text,cipher.decrypt(id,owner,"TEXT",one));
        assertThrows(IllegalArgumentException.class,()->cipher.decrypt(id,UUID.randomUUID(),"TEXT",one));
        assertThrows(IllegalArgumentException.class,()->cipher.decrypt(id,owner,"SMS",one));
        one[one.length-1]^=1;
        assertThrows(IllegalArgumentException.class,()->cipher.decrypt(id,owner,"TEXT",one));
    }
    @Test void invalidKeyRejected(){
        assertThrows(IllegalArgumentException.class,()->new AsyncCipher("bad"));
    }
    @Test void terminalStates(){
        for(String state:java.util.List.of("COMPLETED","FAILED","EXPIRED","CANCELLED"))
            assertTrue(new AsyncModels.Status(UUID.randomUUID(),"TEXT",state,1,5,null,null,null).terminal());
        assertFalse(new AsyncModels.Status(UUID.randomUUID(),"TEXT","QUEUED",0,5,null,null,null).terminal());
    }
}
