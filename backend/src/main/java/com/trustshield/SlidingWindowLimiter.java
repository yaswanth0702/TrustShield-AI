package com.trustshield;

import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.Map;
import java.util.function.LongSupplier;

/** Exact rolling admission window. Each admitted event is inserted and removed once. */
public final class SlidingWindowLimiter {
    private record Event(String account,long time) {}
    private final long duration;
    private final LongSupplier clock;
    private final ArrayDeque<Event> events=new ArrayDeque<>();
    private final Map<String,Integer> accounts=new HashMap<>();

    public SlidingWindowLimiter(long duration,LongSupplier clock) {
        if(duration<=0)throw new IllegalArgumentException("Invalid duration");
        this.duration=duration;this.clock=clock;
    }
    public synchronized boolean admit(String account,int perAccount,int global) {
        if(perAccount<1||global<1)throw new IllegalArgumentException("Invalid limits");
        long now=clock.getAsLong();
        while(!events.isEmpty() && now-events.peekFirst().time()>=duration){
            String expired=events.removeFirst().account();
            accounts.computeIfPresent(expired,(key,count)->count==1?null:count-1);
        }
        if(events.size()>=global||accounts.getOrDefault(account,0)>=perAccount)return false;
        events.addLast(new Event(account,now));
        accounts.merge(account,1,Integer::sum);
        return true;
    }
    synchronized int trackedAccounts(){return accounts.size();}
}
