"""One card, several programs: the voice and the face take turns on the GPU instead of running at the same time
(on Windows, two CUDA programs at once both slow down a lot, and their memory peaks add up).
Only active with SNORA_GPU_LOCK=1 (the one-card setup). The face takes it per small batch, the voice per line,
so the voice never waits more than one face batch."""
import contextlib, os, time

ON = os.environ.get("SNORA_GPU_LOCK") == "1"
PATH = os.path.join(os.environ.get("SNORA_LOCK_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"), "gpu.lock")
# (in Docker the face and voice containers share SNORA_LOCK_DIR, so they can take turns too)


WANT = PATH + ".voice-waiting"


def _lock(f):
    if os.name == "nt":
        import msvcrt; f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl; fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(f):
    if os.name == "nt":
        import msvcrt; f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl; fcntl.flock(f.fileno(), fcntl.LOCK_UN)


@contextlib.contextmanager
def gpu_turn(first=False):
    """first=True (the voice): goes ahead of the face, which steps aside between batches."""
    if not ON:
        yield; return
    if first: open(WANT, "w").close()
    else:
        t = time.time()
        while os.path.exists(WANT) and time.time() - t < 5: time.sleep(0.003)
    f = open(PATH, "a+b")
    try:
        while True:
            try:
                _lock(f); break
            except OSError:
                time.sleep(0.003)
        if first:
            try: os.unlink(WANT)
            except OSError: pass
        try:
            yield
        finally:
            _unlock(f)
    finally:
        f.close()
