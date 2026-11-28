package com.trustshield;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface ScanStore {
    Optional<ScanModels.Result> findById(UUID owner, UUID id);
    List<ScanModels.Result> history(UUID owner,int limit);
    Optional<ScanModels.Result> replay(UUID owner,String key,String fingerprint);
    ScanModels.Result save(UUID owner,String kind,ScanModels.Detection detection,String key,String fingerprint);
    boolean delete(UUID owner,UUID id);
}
