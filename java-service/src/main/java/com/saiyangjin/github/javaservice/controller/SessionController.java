package com.saiyangjin.github.javaservice.controller;

import com.saiyangjin.github.javaservice.common.Result;
import com.saiyangjin.github.javaservice.dto.CreateSessionRequest;
import com.saiyangjin.github.javaservice.dto.UpdateSessionRequest;
import com.saiyangjin.github.javaservice.security.SecurityUtils;
import com.saiyangjin.github.javaservice.service.SessionService;
import com.saiyangjin.github.javaservice.vo.MessageVO;
import com.saiyangjin.github.javaservice.vo.SessionVO;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/sessions")
@RequiredArgsConstructor
public class SessionController {

    private final SessionService sessionService;

    @GetMapping
    public Result<List<SessionVO>> list() {
        return Result.success(sessionService.list(SecurityUtils.currentUserId()));
    }

    @PostMapping
    public Result<SessionVO> create(@RequestBody(required = false) CreateSessionRequest request) {
        String title = request == null ? null : request.getTitle();
        return Result.success(sessionService.create(SecurityUtils.currentUserId(), title));
    }

    @PutMapping("/{sessionId}")
    public Result<SessionVO> updateTitle(@PathVariable String sessionId,
                                         @Valid @RequestBody UpdateSessionRequest request) {
        return Result.success(sessionService.updateTitle(
                SecurityUtils.currentUserId(), sessionId, request.getTitle()));
    }

    @GetMapping("/{sessionId}/messages")
    public Result<List<MessageVO>> messages(@PathVariable String sessionId) {
        return Result.success(
                sessionService.messages(SecurityUtils.currentUserId(), sessionId));
    }

    @DeleteMapping("/{sessionId}")
    public Result<Void> delete(@PathVariable String sessionId) {
        sessionService.delete(SecurityUtils.currentUserId(), sessionId);
        return Result.success();
    }
}
