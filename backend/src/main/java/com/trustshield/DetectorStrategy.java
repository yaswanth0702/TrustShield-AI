package com.trustshield;

public interface DetectorStrategy {
    String type();
    ScanModels.Detection analyze(ScanModels.Request request);
}
