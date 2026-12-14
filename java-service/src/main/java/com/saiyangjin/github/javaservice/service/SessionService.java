package com.saiyangjin.github.javaservice.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.saiyangjin.github.javaservice.common.BusinessException;
import com.saiyangjin.github.javaservice.common.ResultCode;
import com.saiyangjin.github.javaservice.entity.ChatMessage;
import com.saiyangjin.github.javaservice.entity.ChatSession;
import com.saiyangjin.github.javaservice.mapper.ChatMessageMapper;
import com.saiyangjin.github.javaservice.mapper.ChatSessionMapper;
import com.saiyangjin.github.javaservice.vo.MessageVO;
import com.saiyangjin.github.javaservice.vo.SessionVO;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class SessionService {

    private static final String DEFAULT_TITLE = "新对话";

    private final ChatSessionMapper sessionMapper;
    private final ChatMessageMapper messageMapper;

    public List<SessionVO> list(Long userId) {
        return sessionMapper.selectList(new LambdaQueryWrapper<ChatSession>()
                        .eq(ChatSession::getUserId, userId)
                        .orderByDesc(ChatSession::getUpdateTime))
                .stream()
                .map(SessionVO::from)
                .toList();
    }

    public SessionVO create(Long userId, String title) {
        ChatSession session = new ChatSession();
        session.setId(UUID.randomUUID().toString());
        session.setUserId(userId);
        session.setTitle(normalizeTitle(title));
        sessionMapper.insert(session);
        return SessionVO.from(session);
    }

    public ChatSession requireOwned(Long userId, String sessionId) {
        ChatSession session = sessionMapper.selectById(sessionId);
        if (session == null) {
            throw new BusinessException(ResultCode.NOT_FOUND.getCode(), "会话不存在");
        }
        if (!session.getUserId().equals(userId)) {
            throw new BusinessException(ResultCode.FORBIDDEN);
        }
        return session;
    }

    /**
     * 聊天前确保会话存在：
     * - 没传 sessionId：新建；
     * - 传了但库里没有：用这个 id 新建（兼容前端本地生成的 id）；
     * - 已存在：校验归属，必要时用首轮问题更新标题。
     */
    public ChatSession ensureForChat(Long userId, String sessionId, String question) {
        ChatSession session = null;
        if (sessionId != null && !sessionId.isBlank()) {
            session = sessionMapper.selectById(sessionId);
        }

        if (session == null) {
            session = new ChatSession();
            session.setId(sessionId == null || sessionId.isBlank()
                    ? UUID.randomUUID().toString()
                    : sessionId);
            session.setUserId(userId);
            session.setTitle(normalizeTitle(question));
            sessionMapper.insert(session);
            return session;
        }

        if (!session.getUserId().equals(userId)) {
            throw new BusinessException(ResultCode.FORBIDDEN);
        }

        if (DEFAULT_TITLE.equals(session.getTitle()) && question != null && !question.isBlank()) {
            session.setTitle(normalizeTitle(question));
            session.setUpdateTime(LocalDateTime.now());
            sessionMapper.updateById(session);
        }
        return session;
    }

    public SessionVO updateTitle(Long userId, String sessionId, String title) {
        ChatSession session = requireOwned(userId, sessionId);
        session.setTitle(normalizeTitle(title));
        session.setUpdateTime(LocalDateTime.now());
        sessionMapper.updateById(session);
        return SessionVO.from(session);
    }

    public List<MessageVO> messages(Long userId, String sessionId) {
        requireOwned(userId, sessionId);
        return messageMapper.selectList(new LambdaQueryWrapper<ChatMessage>()
                        .eq(ChatMessage::getSessionId, sessionId)
                        .orderByAsc(ChatMessage::getId))
                .stream()
                .map(MessageVO::from)
                .toList();
    }

    public void saveMessage(Long userId, String sessionId, String role, String content, String threadId) {
        ChatMessage message = new ChatMessage();
        message.setSessionId(sessionId);
        message.setUserId(userId);
        message.setRole(role);
        message.setContent(content);
        message.setThreadId(threadId);
        messageMapper.insert(message);
    }

    public void touch(String sessionId) {
        ChatSession session = new ChatSession();
        session.setId(sessionId);
        session.setUpdateTime(LocalDateTime.now());
        sessionMapper.updateById(session);
    }

    public void delete(Long userId, String sessionId) {
        requireOwned(userId, sessionId);
        sessionMapper.deleteById(sessionId);
    }

    private String normalizeTitle(String title) {
        if (title == null || title.isBlank()) {
            return DEFAULT_TITLE;
        }
        String trimmed = title.trim();
        return trimmed.length() > 20 ? trimmed.substring(0, 20) + "…" : trimmed;
    }
}
