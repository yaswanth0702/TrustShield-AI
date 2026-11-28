package com.trustshield;

import java.time.Duration;
import java.util.Optional;
import java.util.function.LongSupplier;

/** One local circuit per detector type. Generation fencing ignores late completions. */
public final class DetectorCircuitBreaker {
    public enum State { CLOSED, OPEN, HALF_OPEN }
    public record Permit(long generation,boolean probe) {}
    private final int threshold;
    private final long cooldown;
    private final LongSupplier clock;
    private long generation, openedAt;
    private int failures;
    private State state=State.CLOSED;

    public DetectorCircuitBreaker(int threshold,Duration cooldown,LongSupplier clock) {
        if(threshold<1||cooldown.isNegative()||cooldown.isZero())throw new IllegalArgumentException("Invalid circuit settings");
        this.threshold=threshold; this.cooldown=cooldown.toNanos(); this.clock=clock;
    }
    public synchronized Optional<Permit> acquire() {
        if(state==State.CLOSED)return Optional.of(new Permit(generation,false));
        if(state==State.OPEN&&clock.getAsLong()-openedAt>=cooldown){
            state=State.HALF_OPEN;
            return Optional.of(new Permit(generation,true));
        }
        return Optional.empty();
    }
    public synchronized void success(Permit permit) {
        if(permit.generation()!=generation)return;
        if(permit.probe()&&state==State.HALF_OPEN){state=State.CLOSED;generation++;failures=0;}
        else if(state==State.CLOSED)failures=0;
    }
    public synchronized void failure(Permit permit) {
        if(permit.generation()!=generation)return;
        if((permit.probe()&&state==State.HALF_OPEN)||(state==State.CLOSED&&++failures>=threshold)){
            state=State.OPEN;openedAt=clock.getAsLong();generation++;
        }
    }
    public synchronized State state(){return state;}
}
