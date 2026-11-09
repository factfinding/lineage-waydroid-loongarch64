// SPDX-License-Identifier: Apache-2.0
// Native Android EGL probe. --as re-execs before Mesa sees the process name.
#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "--as")) {
        char *child[] = {argv[2], NULL};
        execv("/proc/self/exe", child);
        perror("execv");
        return 1;
    }
    if (argc != 1) return 1;
    printf("PROCESS %s\n", getprogname());
    EGLDisplay dpy = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    EGLint major, minor;
    if (!eglInitialize(dpy, &major, &minor)) {
        fprintf(stderr, "eglInitialize: %x\n", eglGetError());
        return 2;
    }
    const EGLint attrs[] = {EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8,
        EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE};
    EGLConfig config;
    EGLint count;
    if (!eglChooseConfig(dpy, attrs, &config, 1, &count) || count != 1) return 3;
    const EGLint context_attrs[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE};
    const EGLint surface_attrs[] = {EGL_WIDTH, 2, EGL_HEIGHT, 2, EGL_NONE};
    EGLContext ctx = eglCreateContext(dpy, config, EGL_NO_CONTEXT, context_attrs);
    EGLSurface surface = eglCreatePbufferSurface(dpy, config, surface_attrs);
    if (!eglMakeCurrent(dpy, surface, surface, ctx)) {
        fprintf(stderr, "eglMakeCurrent: %x\n", eglGetError());
        return 4;
    }
    printf("VENDOR %s\n", glGetString(GL_VENDOR));
    printf("RENDERER %s\n", glGetString(GL_RENDERER));
    printf("VERSION %s\n", glGetString(GL_VERSION));
    printf("GLSL %s\n", glGetString(GL_SHADING_LANGUAGE_VERSION));
    printf("EXTENSIONS %s\n", glGetString(GL_EXTENSIONS));
    const GLenum limits[] = {GL_MAX_TEXTURE_SIZE, GL_MAX_COMBINED_TEXTURE_IMAGE_UNITS,
        GL_MAX_VERTEX_ATTRIBS, GL_MAX_UNIFORM_BUFFER_BINDINGS, GL_MAX_DRAW_BUFFERS};
    for (unsigned i = 0; i < sizeof(limits) / sizeof(limits[0]); i++) {
        GLint value;
        glGetIntegerv(limits[i], &value);
        printf("LIMIT_%x %d\n", limits[i], value);
    }
    glClearColor(1, 0, 0, 1);
    glClear(GL_COLOR_BUFFER_BIT);
    unsigned char pixel[4] = {0};
    glReadPixels(0, 0, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
    printf("PIXEL %u %u %u %u\n", pixel[0], pixel[1], pixel[2], pixel[3]);
    GLenum error = glGetError();
    eglMakeCurrent(dpy, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroySurface(dpy, surface);
    eglDestroyContext(dpy, ctx);
    eglTerminate(dpy);
    return error || pixel[0] != 255 || pixel[1] || pixel[2] || pixel[3] != 255;
}
