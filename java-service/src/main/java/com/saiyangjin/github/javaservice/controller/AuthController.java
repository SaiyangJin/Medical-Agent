package com.saiyangjin.github.javaservice.controller;

import com.saiyangjin.github.javaservice.common.Result;
import com.saiyangjin.github.javaservice.dto.SendSmsRequest;
import com.saiyangjin.github.javaservice.dto.SmsLoginRequest;
import com.saiyangjin.github.javaservice.security.SecurityUtils;
import com.saiyangjin.github.javaservice.service.CaptchaService;
import com.saiyangjin.github.javaservice.service.SmsAuthService;
import com.saiyangjin.github.javaservice.vo.CaptchaVO;
import com.saiyangjin.github.javaservice.vo.LoginVO;
import com.saiyangjin.github.javaservice.vo.UserVO;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/auth")
@RequiredArgsConstructor
public class AuthController {

    private final CaptchaService captchaService;
    private final SmsAuthService smsAuthService;

    @GetMapping("/captcha")
    public Result<CaptchaVO> captcha() {
        return Result.success(captchaService.generate());
    }

    @PostMapping("/sms/send")
    public Result<Void> sendSms(@Valid @RequestBody SendSmsRequest request,
                                HttpServletRequest httpRequest) {
        smsAuthService.sendCode(
                request.getPhone(),
                request.getCaptchaId(),
                request.getCaptchaCode(),
                httpRequest.getRemoteAddr());
        return Result.success();
    }

    @PostMapping("/sms/login")
    public Result<LoginVO> smsLogin(@Valid @RequestBody SmsLoginRequest request) {
        return Result.success(smsAuthService.loginBySms(request));
    }

    @GetMapping("/me")
    public Result<UserVO> me() {
        return Result.success(smsAuthService.me(SecurityUtils.currentUserId()));
    }
}
