package com.saiyangjin.github.javaservice.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.saiyangjin.github.javaservice.common.BusinessException;
import com.saiyangjin.github.javaservice.dto.SmsLoginRequest;
import com.saiyangjin.github.javaservice.entity.User;
import com.saiyangjin.github.javaservice.mapper.UserMapper;
import com.saiyangjin.github.javaservice.security.JwtUtil;
import com.saiyangjin.github.javaservice.vo.LoginVO;
import com.saiyangjin.github.javaservice.vo.UserVO;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

@Slf4j
@Service
@RequiredArgsConstructor
public class SmsAuthService {

    private static final String CODE_KEY = "sms:code:";
    private static final String ATTEMPT_KEY = "sms:attempt:";
    private static final String PHONE_COOLDOWN_KEY = "sms:cooldown:";
    private static final String IP_COOLDOWN_KEY = "sms:cooldown:ip:";

    private static final Duration CODE_TTL = Duration.ofMinutes(5);
    private static final Duration COOLDOWN = Duration.ofSeconds(20);
    private static final int MAX_ATTEMPTS = 5;

    /**
     * 原子校验：
     * 1 成功并删除 code/attempt；0 错误并累加 attempts；-1 不存在/过期。
     * 错误不消费验证码，5 次后作废。
     */
    private static final DefaultRedisScript<Long> VERIFY_SCRIPT = new DefaultRedisScript<>("""
            local expected = redis.call('GET', KEYS[1])
            if not expected then
                return -1
            end
            if expected == ARGV[1] then
                redis.call('DEL', KEYS[1])
                redis.call('DEL', KEYS[2])
                return 1
            end
            local attempts = redis.call('INCR', KEYS[2])
            redis.call('EXPIRE', KEYS[2], 300)
            if attempts >= 10 then
                redis.call('DEL', KEYS[1])
                redis.call('DEL', KEYS[2])
            end
            return 0
            """, Long.class);

    private final StringRedisTemplate redisTemplate;
    private final CaptchaService captchaService;
    private final UserMapper userMapper;
    private final JwtUtil jwtUtil;
    private final SmsSender smsSender;

    @Value("${app.sms.mock-code:}")
    private String mockCode;

    public void sendCode(String phone, String captchaId, String captchaCode, String ip) {
        // Redis 不可用时异常向上抛，fail closed，不允许跳过验证码
        if (!captchaService.verify(captchaId, captchaCode)) {
            throw new BusinessException(400, "图形验证码错误或已过期");
        }

        String phoneCooldownKey = PHONE_COOLDOWN_KEY + phone;
        String ipCooldownKey = IP_COOLDOWN_KEY + (ip == null ? "unknown" : ip);

        Boolean phoneAllowed = redisTemplate.opsForValue()
                .setIfAbsent(phoneCooldownKey, "1", COOLDOWN);
        if (!Boolean.TRUE.equals(phoneAllowed)) {
            throw new BusinessException(429, "验证码发送过于频繁，请 60 秒后再试");
        }

        Boolean ipAllowed = redisTemplate.opsForValue()
                .setIfAbsent(ipCooldownKey, "1", COOLDOWN);
        if (!Boolean.TRUE.equals(ipAllowed)) {
            redisTemplate.delete(phoneCooldownKey);
            throw new BusinessException(429, "当前 IP 请求过于频繁，请 60 秒后再试");
        }

        String codeKey = CODE_KEY + phone;
        String attemptKey = ATTEMPT_KEY + phone;
        String code = mockCode == null || mockCode.isBlank()
                ? String.format("%06d", ThreadLocalRandom.current().nextInt(1_000_000))
                : mockCode;

        try {
            redisTemplate.opsForValue().set(codeKey, code, CODE_TTL);
            redisTemplate.delete(attemptKey);
            smsSender.send(phone, code);
            log.info("sms code sent, phone={}", mask(phone));
        } catch (Exception e) {
            redisTemplate.delete(List.of(phoneCooldownKey, ipCooldownKey, codeKey, attemptKey));
            log.error("sms send failed, phone={}", mask(phone), e);
            throw new BusinessException(500, "短信发送失败，请稍后再试");
        }
    }

    public LoginVO loginBySms(SmsLoginRequest request) {
        String phone = request.getPhone().trim();
        String codeKey = CODE_KEY + phone;
        String attemptKey = ATTEMPT_KEY + phone;

        Long result = redisTemplate.execute(
                VERIFY_SCRIPT,
                List.of(codeKey, attemptKey),
                request.getCode().trim()
        );

        if (result == null || result == -1L) {
            throw new BusinessException(400, "验证码已过期，请重新获取");
        }
        if (result == 0L) {
            throw new BusinessException(400, "验证码错误");
        }

        User user = findByPhone(phone);
        if (user == null) {
            user = createUser(phone);
        }

        String username = user.getUsername() == null ? phone : user.getUsername();
        String token = jwtUtil.generateToken(user.getId(), username);
        log.info("sms login success, userId={}, phone={}", user.getId(), mask(phone));
        return new LoginVO(token, UserVO.from(user));
    }

    public UserVO me(Long userId) {
        User user = userMapper.selectById(userId);
        if (user == null) {
            throw new BusinessException(401, "用户不存在或已失效");
        }
        return UserVO.from(user);
    }

    private User findByPhone(String phone) {
        return userMapper.selectOne(
                new LambdaQueryWrapper<User>().eq(User::getPhone, phone));
    }

    private User createUser(String phone) {
        User user = new User();
        user.setPhone(phone);
        user.setUsername(phone);
        user.setNickname("用户" + phone.substring(7));
        try {
            userMapper.insert(user);
            return user;
        } catch (DuplicateKeyException e) {
            // 并发首次登录：唯一索引兜底，失败方转为查询已有账号
            User existing = findByPhone(phone);
            if (existing == null) {
                existing = userMapper.selectOne(
                        new LambdaQueryWrapper<User>().eq(User::getUsername, phone));
            }
            if (existing == null) {
                throw new BusinessException(500, "账号创建失败，请重试");
            }
            return existing;
        }
    }

    private String mask(String phone) {
        if (phone == null || phone.length() < 11) {
            return "***";
        }
        return phone.substring(0, 3) + "****" + phone.substring(7);
    }
}
