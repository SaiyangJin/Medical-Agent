package com.saiyangjin.github.javaservice.vo;

import com.saiyangjin.github.javaservice.entity.ChatSession;

import java.time.LocalDateTime;

public record SessionVO(String id, String title, LocalDateTime createTime, LocalDateTime updateTime) {

    public static SessionVO from(ChatSession session) {
        return new SessionVO(
                session.getId(),
                session.getTitle(),
                session.getCreateTime(),
                session.getUpdateTime());
    }
}
