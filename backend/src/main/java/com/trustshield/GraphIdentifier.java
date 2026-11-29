package com.trustshield;
import java.net.IDN;
import java.text.Normalizer;
import java.util.Locale;
import org.springframework.http.HttpStatus;
public final class GraphIdentifier {
    private GraphIdentifier(){}
    public static String normalize(String kind,String input){
        if(input==null||input.length()>250||input.codePoints().anyMatch(Character::isISOControl))throw invalid();
        String s=Normalizer.normalize(input.strip(),Normalizer.Form.NFKC).toLowerCase(Locale.ROOT);
        if("DOMAIN".equals(kind)){
            try{s=IDN.toASCII(s,IDN.USE_STD3_ASCII_RULES);}catch(IllegalArgumentException ex){throw invalid();}
            if(s.endsWith("."))s=s.substring(0,s.length()-1);
            if(s.length()>253||!s.matches("(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?"))throw invalid();
        }else if("TEMPLATE".equals(kind)){
            s=s.replaceAll("\\s+"," ");
            if(s.length()<8||s.length()>250)throw invalid();
        }else throw invalid();
        return s;
    }
    private static ApiException invalid(){return new ApiException(HttpStatus.BAD_REQUEST,"INVALID_GRAPH_IDENTIFIER");}
}
