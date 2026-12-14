package com.saiyangjin.github.javaservice.service;

public interface SmsSender {
    void send(String phone, String code);
}
