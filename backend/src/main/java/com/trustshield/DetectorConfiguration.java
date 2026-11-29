package com.trustshield;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DetectorConfiguration {
    @Bean DetectorStrategy textDetector(PythonDetectorClient client) { return strategy("TEXT",client); }
    @Bean DetectorStrategy urlDetector(PythonDetectorClient client) { return strategy("URL",client); }
    @Bean DetectorStrategy urlMlDetector(PythonDetectorClient client) { return strategy("URL_ML",client); }
    @Bean DetectorStrategy smsDetector(PythonDetectorClient client) { return strategy("SMS",client); }

    @Bean DetectorStrategy smsRiskDetector(CombinedRiskDetector combined){return combined("SMS_RISK",combined);}
    @Bean DetectorStrategy urlRiskDetector(CombinedRiskDetector combined){return combined("URL_RISK",combined);}
    private DetectorStrategy combined(String type,CombinedRiskDetector detector){
        return new DetectorStrategy(){
            public String type(){return type;}
            public ScanModels.Detection analyze(ScanModels.Request request){return detector.analyze(request);}
        };
    }
    private DetectorStrategy strategy(String type,PythonDetectorClient client) {
        return new DetectorStrategy() {
            public String type(){return type;}
            public ScanModels.Detection analyze(ScanModels.Request request){return client.analyze(request);}
        };
    }
}
