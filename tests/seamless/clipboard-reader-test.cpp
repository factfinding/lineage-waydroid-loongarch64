// Build on the host with -std=c++17 -pthread and -I <hardware/waydroid/hwcomposer>.
#include "ClipboardReader.h"
#include <cassert>
#include <fcntl.h>

static void waitFor(ClipboardReader& reader, const std::string& text) {
    for (int i = 0; i < 100 && reader.get() != text; ++i)
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    assert(reader.get() == text);
}

int main() {
    ClipboardReader reader;
    int old[2], fresh[2];
    assert(pipe2(old, O_CLOEXEC | O_NONBLOCK) == 0);
    reader.receive(old[0]);
    assert(write(old[1], "partial", 7) == 7);
    std::this_thread::sleep_for(std::chrono::milliseconds(60));
    assert(reader.get().empty()); // Do not publish incomplete transfers.
    assert(pipe2(fresh, O_CLOEXEC | O_NONBLOCK) == 0);
    reader.receive(fresh[0]); // Supersedes a source that never closes its pipe.
    assert(write(fresh[1], "new selection", 13) == 13);
    close(fresh[1]);
    waitFor(reader, "new selection");
    close(old[1]);
    reader.set("local selection");
    waitFor(reader, "local selection");
    int stalled[2];
    assert(pipe2(stalled, O_CLOEXEC | O_NONBLOCK) == 0);
    const auto begin = std::chrono::steady_clock::now();
    {
        ClipboardReader temporary;
        temporary.receive(stalled[0]);
        std::this_thread::sleep_for(std::chrono::milliseconds(60));
    }
    assert(std::chrono::steady_clock::now() - begin < std::chrono::seconds(1));
    close(stalled[1]); // Destruction also cancels a stalled read.
}
