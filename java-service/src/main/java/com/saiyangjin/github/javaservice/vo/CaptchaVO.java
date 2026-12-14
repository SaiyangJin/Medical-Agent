package com.saiyangjin.github.javaservice.vo;

/**
 * captchaId 只用于后续校验，image 是 data:image/png;base64,...，可直接放进 img 的 src。
 */
public record CaptchaVO(String captchaId, String image) {
}
