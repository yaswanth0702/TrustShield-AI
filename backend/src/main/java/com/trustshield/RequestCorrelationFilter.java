package com.trustshield;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestCorrelationFilter extends OncePerRequestFilter {
    public static final String ATTRIBUTE="trustshield.correlationId";
    private static final org.slf4j.Logger log=LoggerFactory.getLogger(RequestCorrelationFilter.class);
    @Override protected void doFilterInternal(HttpServletRequest req,HttpServletResponse res,FilterChain chain)
        throws ServletException,IOException {
        // Generate server-side IDs; never trust arbitrary client-supplied log values.
        String id=UUID.randomUUID().toString();
        req.setAttribute(ATTRIBUTE,id);res.setHeader("X-Correlation-ID",id);
        long start=System.nanoTime();
        MDC.put("correlationId",id);
        try{chain.doFilter(req,res);}
        finally{
            Object route=req.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            log.atInfo().addKeyValue("correlationId",id).addKeyValue("method",req.getMethod())
                .addKeyValue("route",route==null?"unmatched":route.toString())
                .addKeyValue("status",res.getStatus())
                .addKeyValue("durationMs",(System.nanoTime()-start)/1_000_000).log("request_finished");
            MDC.remove("correlationId");
        }
    }
}
