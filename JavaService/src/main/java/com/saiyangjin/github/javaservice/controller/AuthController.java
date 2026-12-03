package com.saiyangjin.github.javaservice.controller;

import com.saiyangjin.github.javaservice.common.Result;
import com.saiyangjin.github.javaservice.dto.LoginRequest;
import com.saiyangjin.github.javaservice.dto.RegisterRequest;
import com.saiyangjin.github.javaservice.security.SecurityUtils;
import com.saiyangjin.github.javaservice.service.AuthService;
import com.saiyangjin.github.javaservice.vo.LoginVO;
import com.saiyangjin.github.javaservice.vo.UserVO;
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

    private final AuthService authService;

    @PostMapping("/register")
    public Result<UserVO> register(@Valid @RequestBody RegisterRequest request) {
        return Result.success(authService.register(request));
    }

    @PostMapping("/login")
    public Result<LoginVO> login(@Valid @RequestBody LoginRequest request) {
        return Result.success(authService.login(request));
    }

    @GetMapping("/me")
    public Result<UserVO> me() {
        return Result.success(authService.me(SecurityUtils.currentUserId()));
    }
}
