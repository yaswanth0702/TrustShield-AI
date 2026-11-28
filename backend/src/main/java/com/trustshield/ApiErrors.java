package com.trustshield;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.server.ResponseStatusException;

@RestControllerAdvice
public class ApiErrors {
    public static ProblemDetail problem(int status,String code,HttpServletRequest request){
        ProblemDetail p=ProblemDetail.forStatus(status);
        p.setTitle(HttpStatus.valueOf(status).getReasonPhrase());
        p.setProperty("code",code);
        Object id=request.getAttribute(RequestCorrelationFilter.ATTRIBUTE);
        if(id!=null){p.setProperty("correlationId",id.toString());p.setInstance(java.net.URI.create("urn:uuid:"+id));}
        // Do not include raw input, exception strings or resource IDs in error bodies.
        return p;
    }
    private ResponseEntity<ProblemDetail> response(int status,String code,HttpServletRequest req){
        return ResponseEntity.status(status).contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem(status,code,req));
    }
    @ExceptionHandler(ApiException.class)
    public ResponseEntity<ProblemDetail> custom(ApiException ex,HttpServletRequest req){
        return response(ex.status().value(),ex.code(),req);
    }
    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<ProblemDetail> status(ResponseStatusException ex,HttpServletRequest req){
        int status=ex.getStatusCode().value();
        String code=switch(status){
            case 400->"INVALID_REQUEST";case 401->"UNAUTHORIZED";case 403->"FORBIDDEN";
            case 404->"NOT_FOUND";case 409->"CONFLICT";case 429->"RATE_LIMITED";case 503->"SERVICE_UNAVAILABLE";
            default->"REQUEST_FAILED";};
        return response(status,code,req);
    }
    @ExceptionHandler({MethodArgumentNotValidException.class,HttpMessageNotReadableException.class,MethodArgumentTypeMismatchException.class})
    public ResponseEntity<ProblemDetail> invalid(Exception ex,HttpServletRequest req){
        return response(400,"INVALID_REQUEST",req);
    }
    @ExceptionHandler({DataAccessResourceFailureException.class,TransientDataAccessException.class,CannotCreateTransactionException.class})
    public ResponseEntity<ProblemDetail> db(Exception ex,HttpServletRequest req){
        return response(503,"DATABASE_UNAVAILABLE",req);
    }
}
