/* Import-time helper for Microsoft KWAJ distribution files. Link libmspack:
 * cc tools/kwaj-expand.c -lmspack -o /tmp/kwaj-expand
 * This reads compressed files; it never loads or executes their contents. */
#include <mspack.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: kwaj-expand INPUT OUTPUT\n"); return 1; }
    int error;
    MSPACK_SYS_SELFTEST(error);
    if (error) return 1;
    struct mskwaj_decompressor *decoder = mspack_create_kwaj_decompressor(NULL);
    if (!decoder) return 1;
    error = decoder->decompress(decoder, argv[1], argv[2]);
    mspack_destroy_kwaj_decompressor(decoder);
    if (error) fprintf(stderr, "KWAJ decompression failed: %d\n", error);
    return error ? 1 : 0;
}
