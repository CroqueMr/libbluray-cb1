"""Probe the shared block-image and folder stream opener with a fake disc."""
from pathlib import Path
import subprocess
import tempfile

disc = Path("src/libbluray/disc/disc.c").read_text()
start = disc.index("BD_FILE_H *disc_open_stream(")
opener = disc[start:disc.index("\n}", start) + 2]
probe = r"""
#include <assert.h>
#include <string.h>
#define DIR_SEP "/"
typedef int BD_DISC;
typedef int BD_FILE_H;
static int handle, calls;
static const char *found;
static BD_FILE_H *disc_open_file(BD_DISC *d, const char *dir, const char *file){
    assert(!strcmp(dir,"BDMV/STREAM"));
    ++calls;
    return !strcmp(file,found) ? &handle : NULL;
}
static BD_FILE_H *_open_stream(BD_DISC *d, BD_FILE_H *f, const char *file){
    assert(!strcmp(file,found));
    return f;
}
""" + opener + r"""
int main(void){
    BD_DISC d = 0;
    found="00123.fmts";
    assert(disc_open_stream(&d,found)==&handle && calls==1);
    calls=0; found="00123.m2ts";
    assert(disc_open_stream(&d,"00123.fmts")==&handle && calls==2);
    calls=0;
    assert(disc_open_stream(&d,found)==&handle && calls==1);
    calls=0;
    assert(!disc_open_stream(&d,"00000.fmts") && calls==2);
    calls=0;
    assert(!disc_open_stream(&d,"00123.ssif") && calls==1);
    assert(!disc_open_stream(&d,".fmts") && calls==2);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "clip"
    subprocess.run(["cc", "-std=c11", "-fsanitize=address,undefined", "-x", "c", "-", "-o", exe],
                   input=probe, text=True, check=True)
    subprocess.run([exe], check=True)
