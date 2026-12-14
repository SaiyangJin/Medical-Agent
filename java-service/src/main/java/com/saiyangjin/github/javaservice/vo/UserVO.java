package com.saiyangjin.github.javaservice.vo;

import com.saiyangjin.github.javaservice.entity.User;

public record UserVO(Long id, String username, String nickname) {

    public static UserVO from(User user) {
        return new UserVO(user.getId(), user.getUsername(), user.getNickname());
    }
}
