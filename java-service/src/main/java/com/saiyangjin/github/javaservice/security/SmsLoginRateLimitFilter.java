package com.saiyangjin.github.javaservice.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.saiyangjin.github.javaservice.common.Result;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.time.Duration;

/**
 * /auth/sms/login 的 IP 限流：固定窗口计数器，Redis 存储。
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 11)
@RequiredArgsConstructor
public class SmsLoginRateLimitFilter extends OncePerRequestFilter {

    private static final String KEY_PREFIX = "rate:sms-login:";

    private final StringRedisTemplate redisTemplate;
    private final ObjectMapper objectMapper;

    @Value("${rate-limit.sms-login-per-minute:5}")
    private int limitPerMinute;

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return !"/auth/sms/login".equals(request.getRequestURI());
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain filterChain)
            throws ServletException, IOException {

        String ip = request.getRemoteAddr();
        long minute = System.currentTimeMillis() / 60_000L;
        String key = KEY_PREFIX + ip + ":" + minute;

        Long count = redisTemplate.opsForValue().increment(key);
        if (count != null && count == 1L) {
            redisTemplate.expire(key, Duration.ofSeconds(70));
        }

        if (count != null && count > limitPerMinute) {
            response.setStatus(429);
            response.setHeader("Retry-After", "60");
            response.setContentType(MediaType.APPLICATION_JSON_VALUE);
            response.setCharacterEncoding("UTF-8");
            response.getWriter().write(objectMapper.writeValueAsString(
                    Result.error(429, "登录请求过于频繁，请稍后再试")));
            return;
        }

        filterChain.doFilter(request, response);
    }
}
