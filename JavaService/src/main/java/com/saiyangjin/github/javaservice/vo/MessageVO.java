package com.saiyangjin.github.javaservice.vo;

import com.saiyangjin.github.javaservice.entity.ChatMessage;

import java.time.LocalDateTime;

public record MessageVO(Long id, String role, String content, String threadId, LocalDateTime createTime) {

    public static MessageVO from(ChatMessage message) {
        return new MessageVO(
                message.getId(),
                message.getRole(),
                message.getContent(),
                message.getThreadId(),
                message.getCreateTime());
    }
}
