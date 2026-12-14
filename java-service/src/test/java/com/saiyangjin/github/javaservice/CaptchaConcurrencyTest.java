package com.saiyangjin.github.javaservice;

import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class CaptchaConcurrencyTest {

    private static final String TARGET_URL = "http://localhost:8081/auth/captcha";
    private static final int CONCURRENCY = 100;

    public static void main(String[] args) throws InterruptedException {
        // 1. 创建 WebClient（复用实例，内置连接池）
        WebClient webClient = WebClient.builder()
                .baseUrl(TARGET_URL)
                .build();

        AtomicInteger successCount = new AtomicInteger(0);
        AtomicInteger failCount = new AtomicInteger(0);
        CountDownLatch latch = new CountDownLatch(CONCURRENCY);

        long startTime = System.currentTimeMillis();

        // 2. 生成100个并发请求并订阅
        Flux.range(1, CONCURRENCY)
                .flatMap(i -> webClient.get()
                                .retrieve()
                                .bodyToMono(String.class)
                                .doOnSuccess(body -> successCount.incrementAndGet())
                                .doOnError(e -> failCount.incrementAndGet())
                                .onErrorResume(e -> Mono.empty())
                                .timeout(Duration.ofSeconds(10)),
                        CONCURRENCY  // ← 关键：限制最大并发数为100
                )
                .doFinally(signal -> {
                    long elapsed = System.currentTimeMillis() - startTime;
                    System.out.println("===== 测试完成 =====");
                    System.out.println("总请求数: " + CONCURRENCY);
                    System.out.println("成功: " + successCount.get());
                    System.out.println("失败: " + failCount.get());
                    System.out.println("总耗时: " + elapsed + "ms");
                    System.out.println("QPS: " + String.format("%.2f", CONCURRENCY * 1000.0 / elapsed));
                })
                .subscribe();

        // 3. 等待所有请求完成（测试用，生产环境不应block）
        latch.await(30, java.util.concurrent.TimeUnit.SECONDS);
    }
}