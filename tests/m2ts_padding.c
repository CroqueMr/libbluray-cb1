#include "libbluray/decoders/m2ts_filter.h"
#include "util/logging.h"
#include <assert.h>
#include <string.h>

uint32_t debug_mask = 0;
void bdpriv_debug(const char *file, int line, uint32_t mask, const char *format, ...) {}

int main(void)
{
    uint8_t block[6144] = {0};
    M2TS_FILTER *filter = m2ts_filter_init(0, -1, 1, 1, 1, 1, 1);
    assert(filter);
    m2ts_filter_seek(filter, 32, 0);
    for (unsigned i = 0; i < 32; ++i) {
        uint8_t *p = block + i * 192;
        p[4] = 0x47;
        p[5] = i == 3 ? 0x40 : 0x51 + i % 4;
        p[7] = 0x10;
        p[10] = 1;
    }
    uint8_t pat[192];
    memcpy(pat, block + 3 * 192, sizeof(pat));
    m2ts_filter(filter, block);
    for (unsigned i = 0; i < 3; ++i) {
        const uint8_t *p = block + i * 192;
        assert(p[4] == 0x47 && p[5] == 0x1f && p[6] == 0xff);
    }
    assert(!memcmp(pat, block + 3 * 192, sizeof(pat)));
    m2ts_filter_close(&filter);
}
