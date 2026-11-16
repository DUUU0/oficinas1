package com.projeto.oficinas_backend.config;

import java.nio.charset.StandardCharsets;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.server.MimeMappings;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.boot.web.server.servlet.ConfigurableServletWebServerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.util.UriUtils;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebConfig implements WebMvcConfigurer {

    @Value("${videos.diretorio}")
    private String diretorioVideos;

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        String pasta = diretorioVideos.replace('\\', '/');
        if (!pasta.endsWith("/")) {
            pasta += "/";
        }
        registry.addResourceHandler("/videos/**")
                .addResourceLocations("file:" + pasta);
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(new HandlerInterceptor() {
            @Override
            public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) {
                if (request.getParameter("download") != null) {
                    String caminho = request.getRequestURI();
                    String arquivo = UriUtils.decode(caminho.substring(caminho.lastIndexOf('/') + 1), StandardCharsets.UTF_8);
                    response.setHeader(HttpHeaders.CONTENT_DISPOSITION,
                            ContentDisposition.attachment().filename(arquivo, StandardCharsets.UTF_8).build().toString());
                }
                return true;
            }
        }).addPathPatterns("/videos/**");
    }

    @Bean
    public WebServerFactoryCustomizer<ConfigurableServletWebServerFactory> mimeLegendas() {
        return factory -> {
            MimeMappings mapeamentos = new MimeMappings();
            mapeamentos.add("vtt", "text/vtt;charset=utf-8");
            factory.addMimeMappings(mapeamentos);
        };
    }
}
