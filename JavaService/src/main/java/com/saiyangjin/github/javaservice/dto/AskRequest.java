package com.saiyangjin.github.javaservice.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;

@Data
public class AskRequest {

    @NotBlank(message = "问题不能为空")
    @Schema(description = "用户问题", example = "最近总是出汗、心跳快，可能是什么原因？")
    private String question;

    @NotBlank(message = "thread_id 不能为空")
    @Schema(description = "本轮请求的 thread id，用于 checkpointer", example = "0f2c...")
    @JsonProperty("thread_id")
    private String threadId;

    @Schema(description = "会话 id，用于 Java 会话表和 Python Redis 历史", example = "8c1a...")
    @JsonProperty("session_id")
    private String sessionId;

    @JsonProperty("user_id")
    private String userId;
}
