"""Exercise seek, presentation and still-menu state in the native library."""
from pathlib import Path
import subprocess
import tempfile
import unittest


def body(text, signature):
    start = text.index('{', text.index(signature))
    return text[start:text.index('\n}', start) + 2]


def run(program):
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / 'probe'
        subprocess.run(['cc', '-std=c11', '-fsanitize=address,undefined',
                        '-x', 'c', '-', '-o', binary],
                       input=program, text=True, check=True)
        subprocess.run([binary], check=True)


class StillDelivery(unittest.TestCase):
    def test_seek_reuses_only_matching_interactive_graphics(self):
        src = Path('src/libbluray/bluray.c').read_text()
        program = r'''
#include <stdint.h>
#include <assert.h>
#include <string.h>
#define BD_DEBUG(...)
typedef struct { int ref; } NAV_CLIP;
typedef struct { struct { unsigned count; NAV_CLIP clip[2]; } clip_list; } PATH;
typedef struct { unsigned sub_path_count; PATH sub_path[2]; } TITLE;
typedef struct { const NAV_CLIP *clip; void *buf; } PRELOAD;
typedef struct { TITLE *title; void *graphics_controller; PRELOAD st_ig; } BLURAY;
static int path,loads,fail;
static unsigned subclip;
static void _close_preload(PRELOAD *p) { memset(p,0,sizeof(*p)); }
static int _preload_m2ts(BLURAY *b, PRELOAD *p) { loads++;p->buf=b;return !fail; }
static int _find_ig_stream(BLURAY *b,uint16_t *pid,int *sub,unsigned *clip) {
 *sub=path;*clip=subclip;*pid=0x1400;return 1;
}
static int _preload_ig_subpath(BLURAY *bd) @PRELOAD@
int main(void) {
 TITLE title={.sub_path_count=2};
 title.sub_path[0].clip_list.count=title.sub_path[1].clip_list.count=1;
 BLURAY b={.title=&title,.graphics_controller=&title};
 assert(_preload_ig_subpath(&b)==1 && loads==1);
 assert(_preload_ig_subpath(&b)==1 && loads==1 && b.st_ig.buf==&b);
 path=1;
 assert(_preload_ig_subpath(&b)==1 && loads==2);
 assert(b.st_ig.clip==&title.sub_path[1].clip_list.clip[0]);
 path=-1;
 assert(!_preload_ig_subpath(&b) && !b.st_ig.clip && !b.st_ig.buf);
 path=2;
 assert(_preload_ig_subpath(&b)<0 && !b.st_ig.clip);
 path=0;subclip=1;
 assert(_preload_ig_subpath(&b)<0 && !b.st_ig.clip);
 subclip=0;fail=1;
 assert(!_preload_ig_subpath(&b) && !b.st_ig.buf && !b.st_ig.clip);
 fail=0;
 assert(_preload_ig_subpath(&b)==1 && loads==4);
}
'''
        run(program.replace('@PRELOAD@', body(src, 'static int _preload_ig_subpath(BLURAY *bd)\n')))

    def test_seek_drops_skipped_branches_but_preserves_position_for_java(self):
        src = Path('src/libbluray/bluray.c').read_text()
        program = r'''
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
enum {BDJ_EVENT_MARK=1,BDJ_EVENT_PLAYITEM,BDJ_EVENT_CHAPTER,BDJ_EVENT_END_OF_PLAYLIST,
      BDJ_EVENT_SEEK,BDJ_EVENT_STOP};
typedef struct {uint32_t seq;int is_time;unsigned ev,param;} Entry;
typedef struct {
  unsigned bdj_pt_count,bdj_pt_head,bdj_pt_clock_epoch,bdj_pt_advertised_seq;
  uint64_t bdj_pt_position,bdj_pt_last_psr_time;
  uint32_t bdj_pt_playitem,bdj_pt_chapter;
  Entry bdj_pt_queue[5];
  void* bdjava;
  int mutex;
} BLURAY;
#define bd_mutex_lock(m)
#define bd_mutex_unlock(m)
#define _queue_event(...)
static int _bdj_pt_active(BLURAY *b){return 1;}
static int sent,closed;
static unsigned order[16];
static void _bdj_pt_deliver(BLURAY* b,unsigned i){order[sent++]=b->bdj_pt_queue[i].ev;}
static void _bdj_pt_push(BLURAY *b,int t,unsigned e,unsigned p,uint64_t u){assert(0);}
static int bdj_process_event(void *j,unsigned ev,unsigned p){order[sent++]=ev;return 0;}
static void bdj_close(void *j){closed++;}
@MODE@
static void _bdj_pt_rebase(BLURAY *bd) @REBASE@
static void _bdj_pt_release(BLURAY *bd,uint32_t upto,BDJ_RELEASE_MODE mode) @RELEASE@
static int _bdj_event(BLURAY *bd,unsigned ev,unsigned param) @EVENT@
static void _close_bdj(BLURAY *bd) @CLOSE@
void bd_bdj_release_all(BLURAY *bd) @ALL@
void bd_bdj_set_playback_time_at_epoch(BLURAY *bd,uint32_t epoch,uint64_t time) @TICK@
int main(void){
  BLURAY b={.bdjava=&b,.bdj_pt_head=4,.bdj_pt_count=5,.bdj_pt_clock_epoch=10,
      .bdj_pt_queue={{2,0,BDJ_EVENT_MARK},{3,0,BDJ_EVENT_CHAPTER},
                     {4,0,BDJ_EVENT_END_OF_PLAYLIST},{5,1,0},{1,0,BDJ_EVENT_PLAYITEM}}};
  _bdj_event(&b,BDJ_EVENT_SEEK,90000);
  assert(!b.bdj_pt_count && b.bdj_pt_clock_epoch==11);
  assert(sent==4 && order[0]==BDJ_EVENT_PLAYITEM && order[1]==BDJ_EVENT_CHAPTER);
  assert(!order[2] && order[3]==BDJ_EVENT_SEEK && b.bdj_pt_position==180000);
  bd_bdj_set_playback_time_at_epoch(&b,10,57);assert(b.bdj_pt_position==180000);
  bd_bdj_set_playback_time_at_epoch(&b,11,205000);
  b.bdj_pt_head=0;b.bdj_pt_count=3;
  _bdj_pt_release(&b,3,RELEASE_THROUGH_SEQ);
  assert(sent==6 && order[4]==BDJ_EVENT_MARK && order[5]==BDJ_EVENT_CHAPTER);
  bd_bdj_release_all(&b);
  assert(sent==7 && order[6]==BDJ_EVENT_END_OF_PLAYLIST && b.bdj_pt_position==205000);
  bd_bdj_set_playback_time_at_epoch(&b,11,0);assert(b.bdj_pt_position==205000);
  b.bdj_pt_head=0;b.bdj_pt_count=3;
  _close_bdj(&b);
  assert(sent==7 && closed==1 && !b.bdj_pt_count && !b.bdjava && b.bdj_pt_position==205000);
}
'''
        end = src.index('} BDJ_RELEASE_MODE;') + len('} BDJ_RELEASE_MODE;')
        program = program.replace('@MODE@', src[src.rindex('typedef enum', 0, end):end])
        for token, signature in [('REBASE', 'static void _bdj_pt_rebase('),
                                 ('RELEASE', 'static void _bdj_pt_release(BLURAY *bd, uint32_t upto, BDJ_RELEASE_MODE mode)\n'),
                                 ('EVENT', 'static int _bdj_event(BLURAY *bd, unsigned ev, unsigned param)\n'),
                                 ('CLOSE', 'static void _close_bdj(BLURAY *bd)\n'),
                                 ('ALL', 'void bd_bdj_release_all('),
                                 ('TICK', 'void bd_bdj_set_playback_time_at_epoch(')]:
            program = program.replace('@' + token + '@', body(src, signature))
        run(program)


if __name__ == '__main__':
    unittest.main()
