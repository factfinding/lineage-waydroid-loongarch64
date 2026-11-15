"""Patch hardware/waydroid/hwcomposer: never submit a non-dma-buf fd, and do not
reuse a cached wl_buffer whose handle now refers to another dma-buf."""
import os

root = os.path.expanduser("~/aosp-la64/lineage-waydroid-23.2/hardware/waydroid/hwcomposer")


def edit(name, old, new):
    p = os.path.join(root, name)
    s = open(p).read()
    assert s.count(old) == 1, (name, old[:70], s.count(old))
    open(p, "w").write(s.replace(old, new))


edit("wayland-hwc.h", """    bool isShm = false;
    void *shm_data = nullptr;
    int size = 0;

    ~buffer();
};""", """    bool isShm = false;
    void *shm_data = nullptr;
    int size = 0;
    // Inode of the submitted dma-buf (0 for SHM/android_wlegl buffers). A
    // buffer_handle_t can be freed and its address reused, so the cache also
    // checks that the handle still refers to this dma-buf.
    uint64_t dmabuf_ino = 0;

    ~buffer();
};""")

edit("gralloc_handler.h", """std::unique_ptr<buffer> create_android_wl_buffer(display *display, const buffer_metadata& metadata, buffer_handle_t target);""",
     """std::unique_ptr<buffer> create_android_wl_buffer(display *display, const buffer_metadata& metadata, buffer_handle_t target);
// Inode of `fd` on the dma-buf pseudo filesystem, or 0 when it is not a dma-buf.
uint64_t dmabuf_inode(int fd);""")
edit("gralloc_handler.h", """    using update_shm_buffer_func = void (*)(display *display, buffer *buffer);
""", """    using update_shm_buffer_func = void (*)(display *display, buffer *buffer);
    using primary_fd_func = int (*)(buffer_handle_t handle);
""")
edit("gralloc_handler.h", """    update_shm_buffer_func update_shm_buffer_impl;
""", """    update_shm_buffer_func update_shm_buffer_impl;
    primary_fd_func primary_fd_impl = nullptr;
""")
edit("gralloc_handler.h", """    static update_shm_buffer_func select_update_shm_buffer_impl(GrallocType gralloc_type);
""", """    static update_shm_buffer_func select_update_shm_buffer_impl(GrallocType gralloc_type);
    static primary_fd_func select_primary_fd_impl(GrallocType gralloc_type);
""")
edit("gralloc_handler.h", """    void update_shm_buffer(display *display, buffer *buffer) const {
        update_shm_buffer_impl(display, buffer);
    }""", """    void update_shm_buffer(display *display, buffer *buffer) const {
        update_shm_buffer_impl(display, buffer);
    }
    // The dma-buf inode the handle's first plane refers to now, or 0.
    uint64_t dmabuf_inode(buffer_handle_t handle) const {
        const int fd = primary_fd_impl ? primary_fd_impl(handle) : -1;
        return fd >= 0 ? ::dmabuf_inode(fd) : 0;
    }""")

edit("gralloc_handler.cpp", """#include <linux/memfd.h>
#include <sys/syscall.h>""", """#include <linux/magic.h>
#include <linux/memfd.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/vfs.h>""")
edit("gralloc_handler.cpp", """std::unique_ptr<buffer> create_dmabuf_wl_buffer(display *display, const buffer_metadata& metadata,
                                                                int prime_fd, int drm_format, int byte_stride,
                                                                int offset, uint64_t modifier, buffer_handle_t handle)
{
    assert(prime_fd >= 0);
""", """uint64_t dmabuf_inode(int fd) {
    struct statfs fs;
    struct stat st;
    if (fd < 0 || fstatfs(fd, &fs) != 0 || fs.f_type != DMA_BUF_MAGIC || fstat(fd, &st) != 0)
        return 0;
    return st.st_ino;
}

std::unique_ptr<buffer> create_dmabuf_wl_buffer(display *display, const buffer_metadata& metadata,
                                                                int prime_fd, int drm_format, int byte_stride,
                                                                int offset, uint64_t modifier, buffer_handle_t handle)
{
    // A stale buffer_handle_t still carries fd numbers that the process may
    // have reused, e.g. for a sync_file fence. Compositors that validate the
    // import up front (wlroots) answer a bad dma-buf with a fatal protocol
    // error and drop the whole connection, so skip such a buffer instead.
    const uint64_t inode = dmabuf_inode(prime_fd);
    if (!inode) {
        static int reported = 0;
        if (reported < 20) {
            ++reported;
            ALOGE("%s: fd %d of a %ux%u buffer is not a dma-buf (stale gralloc handle?); skipping it",
                  __func__, prime_fd, metadata.width, metadata.height);
        }
        return nullptr;
    }
""")
edit("gralloc_handler.cpp", """    buf->wl_buffer = zwp_linux_buffer_params_v1_create_immed(params, buf->metadata.width, buf->metadata.height, drm_format, 0);
    wl_buffer_add_listener(buf->wl_buffer, &buffer_listener, nullptr);
""", """    buf->wl_buffer = zwp_linux_buffer_params_v1_create_immed(params, buf->metadata.width, buf->metadata.height, drm_format, 0);
    wl_buffer_add_listener(buf->wl_buffer, &buffer_listener, nullptr);
    buf->dmabuf_ino = inode;
""")
edit("gralloc_handler.cpp", """gralloc_handler::gralloc_handler(display *display)
    : get_buffer_metadata_impl(select_get_buffer_metadata_impl(display->gtype))
    , create_buffer_impl(select_create_buffer_impl(display, display->gtype))
    , update_shm_buffer_impl(select_update_shm_buffer_impl(display->gtype)) { }""",
"""static int primary_fd_gbm(buffer_handle_t handle) {
    return reinterpret_cast<const gralloc_handle_t *>(handle)->prime_fd;
}
static int primary_fd_cros(buffer_handle_t handle) {
    return reinterpret_cast<const cros_gralloc_handle *>(handle)->fds[0];
}

gralloc_handler::primary_fd_func gralloc_handler::select_primary_fd_impl(GrallocType gralloc_type) {
    switch (gralloc_type) {
        case GrallocType::GRALLOC_GBM:
            return primary_fd_gbm;
        case GrallocType::GRALLOC_CROS:
            return primary_fd_cros;
        default:
            return nullptr;
    }
}

gralloc_handler::gralloc_handler(display *display)
    : get_buffer_metadata_impl(select_get_buffer_metadata_impl(display->gtype))
    , create_buffer_impl(select_create_buffer_impl(display, display->gtype))
    , update_shm_buffer_impl(select_update_shm_buffer_impl(display->gtype))
    , primary_fd_impl(select_primary_fd_impl(display->gtype)) { }""")

edit("hwcomposer.cpp", """            if (it->second->metadata != metadata) {
                pdev->display->buffer_map.erase(it);""", """            if (it->second->metadata != metadata ||
                (it->second->dmabuf_ino &&
                 it->second->dmabuf_ino != pdev->gralloc_handler.dmabuf_inode(handle))) {
                // A freed handle's address now names another (or no) dma-buf.
                pdev->display->buffer_map.erase(it);""")
print("ok")
