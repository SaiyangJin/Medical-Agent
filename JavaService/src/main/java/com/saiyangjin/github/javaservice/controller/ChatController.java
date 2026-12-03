package com.saiyangjin.github.javaservice.controller;

import com.saiyangjin.github.javaservice.dto.AskRequest;
import com.saiyangjin.github.javaservice.security.SecurityUtils;
import com.saiyangjin.github.javaservice.service.ChatService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
@RequiredArgsConstructor
public class ChatController {

    private final ChatService chatService;

    @PostMapping("/test")
    public String test() {
        return chatService.test();
    }

    /**
     * 正常对话：SSE 流式返回。
     */
    @PostMapping("/chat")
    public SseEmitter chat(@Valid @RequestBody AskRequest request) {
        return chatService.chat(SecurityUtils.currentUserId(), request);
    }

    /**
     * 中断续跑：同一个 thread_id，输入为 None。
     */
    @PostMapping("/retry")
    public SseEmitter retry(@Valid @RequestBody AskRequest request) {
        return chatService.retry(SecurityUtils.currentUserId(), request);
    }
}
