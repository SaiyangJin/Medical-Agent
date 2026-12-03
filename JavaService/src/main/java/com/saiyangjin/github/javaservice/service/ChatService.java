package com.saiyangjin.github.javaservice.service;

import com.saiyangjin.github.javaservice.client.PyAgentStreamClient;
import com.saiyangjin.github.javaservice.dto.AskRequest;
import com.saiyangjin.github.javaservice.entity.ChatSession;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@Slf4j
@Service
@RequiredArgsConstructor
public class ChatService {

    private final PyAgentStreamClient pyAgentStreamClient;
    private final SessionService sessionService;

    public String test() {
        return pyAgentStreamClient.test();
    }

    public SseEmitter chat(Long userId, AskRequest request) {
        return stream(userId, request, false);
    }

    public SseEmitter retry(Long userId, AskRequest request) {
        return stream(userId, request, true);
    }

    private SseEmitter stream(Long userId, AskRequest request, boolean retry) {
        ChatSession session = sessionService.ensureForChat(
                userId, request.getSessionId(), request.getQuestion());
        request.setSessionId(session.getId());
        request.setUserId(String.valueOf(userId));

        // 正常对话才落用户消息；续跑时问题已经存在
        if (!retry) {
            sessionService.saveMessage(
                    userId, session.getId(), "USER", request.getQuestion(), request.getThreadId());
        }

        // 流式回调可能跨线程，用线程安全的 StringBuffer
        StringBuffer answer = new StringBuffer();
        AtomicBoolean saved = new AtomicBoolean(false);
        SseEmitter emitter = new SseEmitter(0L);

        Runnable saveAssistant = () -> saveAssistantOnce(
                saved, userId, session.getId(), request.getThreadId(), answer);

        Flux<ServerSentEvent<String>> flux = retry
                ? pyAgentStreamClient.retry(request)
                : pyAgentStreamClient.chat(request);

        Disposable disposable = flux
                .publishOn(Schedulers.boundedElastic())
                .subscribe(
                        event -> {
                            if (event.data() == null) {
                                return;
                            }
                            if ("done".equals(event.event())) {
                                // done 里是最终答案，直接覆盖累积内容
                                answer.setLength(0);
                                answer.append(event.data());
                            } else {
                                answer.append(event.data());
                            }
                            try {
                                SseEmitter.SseEventBuilder builder =
                                        SseEmitter.event().data(event.data());
                                if (event.event() != null) {
                                    builder.name(event.event());
                                }
                                emitter.send(builder);
                            } catch (IOException e) {
                                saveAssistant.run();
                                emitter.completeWithError(e);
                            }
                        },
                        error -> {
                            log.error("调用 Python Agent 失败", error);
                            saveAssistant.run();
                            emitter.completeWithError(error);
                        },
                        () -> {
                            saveAssistant.run();
                            emitter.complete();
                        });

        // 前端断开 / 超时 / 异常时，停止对 Python 的订阅，并尽量保存已生成的内容
        emitter.onCompletion(() -> {
            disposable.dispose();
            saveAssistant.run();
        });
        emitter.onTimeout(() -> {
            disposable.dispose();
            saveAssistant.run();
        });
        emitter.onError(error -> {
            disposable.dispose();
            saveAssistant.run();
        });
        return emitter;
    }

    private void saveAssistantOnce(AtomicBoolean saved,
                                   Long userId,
                                   String sessionId,
                                   String threadId,
                                   StringBuffer answer) {
        if (answer.isEmpty() || !saved.compareAndSet(false, true)) {
            return;
        }
        try {
            sessionService.saveMessage(
                    userId, sessionId, "ASSISTANT", answer.toString(), threadId);
            sessionService.touch(sessionId);
        } catch (Exception e) {
            log.error("保存助手消息失败, sessionId={}", sessionId, e);
        }
    }
}
