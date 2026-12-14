package com.saiyangjin.github.javaservice.config;

import com.saiyangjin.github.javaservice.client.PyAgentStreamClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
public class WebClientConfig {

    @Bean
    public WebClient pyWebClient(@Value("${agent.base-url}") String baseUrl) {
        return WebClient.builder().baseUrl(baseUrl).build();
    }
    @Bean
    public PyAgentStreamClient pyAgentClient(WebClient webClient){
        //代理实现类
        return HttpServiceProxyFactory
                .builderFor(WebClientAdapter.create(webClient))
                .build()
                .createClient(PyAgentStreamClient.class);
    }

}
