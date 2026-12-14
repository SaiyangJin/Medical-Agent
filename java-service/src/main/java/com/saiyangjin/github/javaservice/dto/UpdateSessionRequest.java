package com.saiyangjin.github.javaservice.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

@Data
public class UpdateSessionRequest {

    @NotBlank(message = "会话名称不能为空")
    @Size(max = 20, message = "会话名称最长 20 个字符")
    private String title;
}
