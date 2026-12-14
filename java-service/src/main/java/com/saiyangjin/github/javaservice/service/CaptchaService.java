package com.saiyangjin.github.javaservice.service;

import cn.hutool.captcha.CaptchaUtil;
import cn.hutool.captcha.LineCaptcha;
import com.saiyangjin.github.javaservice.vo.CaptchaVO;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class CaptchaService {

    private static final String KEY_PREFIX = "java:captcha:";
    private static final Duration TTL = Duration.ofMinutes(2);

    private final StringRedisTemplate redisTemplate;

    /**
     * 生成图形验证码：答案只放 Redis，前端只拿 captchaId 和图片。
     */
    public CaptchaVO generate() {
        LineCaptcha captcha = CaptchaUtil.createLineCaptcha(120, 40, 4, 80);
        String captchaId = UUID.randomUUID().toString().replace("-", "");

        redisTemplate.opsForValue().set(KEY_PREFIX + captchaId, captcha.getCode(), TTL);

        return new CaptchaVO(captchaId, captcha.getImageBase64Data());
    }

    /**
     * 校验并消费验证码：无论成功还是失败，captchaId 都会被删除，前端必须重新获取。
     * getAndDelete 保证并发下同一个验证码只能被消费一次。
     */
    public boolean verify(String captchaId, String code) {
        if (captchaId == null || captchaId.isBlank()) {
            return false;
        }

        String key = KEY_PREFIX + captchaId;
        //redis的api，getAndDelete，获取完立刻删除，redis自带原子性，所以一个key只能获取一次。
        String expected = redisTemplate.opsForValue().getAndDelete(key);
        if (expected == null || code == null || code.isBlank()) {
            return false;
        }

        return expected.equalsIgnoreCase(code.trim());
    }
}
