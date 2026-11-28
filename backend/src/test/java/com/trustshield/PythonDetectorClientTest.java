package com.trustshield;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class PythonDetectorClientTest {
    @Test void retriesTransientStatusOnlyOnce(){
        var builder=RestClient.builder().baseUrl("http://detector");
        var server=MockRestServiceServer.bindTo(builder).build();
        var client=new PythonDetectorClient(builder.build(),new SimpleMeterRegistry());
        server.expect(requestTo("http://detector/analyze")).andRespond(withStatus(HttpStatus.BAD_GATEWAY));
        server.expect(requestTo("http://detector/analyze")).andRespond(withSuccess(
            "{\"score\":15,\"level\":\"LIMITED_SIGNALS\",\"evidence\":[],\"method\":\"heuristic-v1\"}",MediaType.APPLICATION_JSON));
        assertEquals(15,client.analyze(new ScanModels.Request("TEXT","act now")).score());
        server.verify();
    }
    @Test void invalidInputDoesNotRetry(){
        var builder=RestClient.builder().baseUrl("http://detector");
        var server=MockRestServiceServer.bindTo(builder).build();
        var client=new PythonDetectorClient(builder.build(),new SimpleMeterRegistry());
        server.expect(requestTo("http://detector/analyze")).andRespond(withStatus(HttpStatus.UNPROCESSABLE_ENTITY));
        assertEquals("INVALID_SCAN_INPUT",assertThrows(ApiException.class,
            ()->client.analyze(new ScanModels.Request("URL","invalid"))).code());
        server.verify();
    }
}
