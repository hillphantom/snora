"""Which graphics card Snora uses: NVIDIA (CUDA) or Intel Arc (XPU), picked on its own.
SNORA_GPU=cuda / xpu / cpu forces one.

Intel cards: PyTorch's XPU build gives wrong numbers from softmax / log_softmax when the last dimension is just over
1024 (1025, 1100; 1024 and 2048 are fine; seen with torch 2.16.0+xpu on an Arc Pro B60). Her voice model's audio
vocabulary is exactly 1025, so without the fix below she speaks pure noise. The fix computes the same thing another
way (x - logsumexp(x)), exact to about 1e-6, and only for tensors on an Intel card."""
import os
import torch
import torch.nn.functional as F


def _pick():
    want = os.environ.get("SNORA_GPU", "").lower()
    if want: return want
    if torch.cuda.is_available(): return "cuda"
    if hasattr(torch, "xpu") and torch.xpu.is_available(): return "xpu"
    return "cpu"


KIND = _pick()
DEVICE = torch.device(f"{KIND}:0" if KIND in ("cuda", "xpu") else "cpu")
_api = getattr(torch, KIND, None) if KIND in ("cuda", "xpu") else None


def card():
    """Name and memory (GB) of the card, or None without one."""
    if not _api: return None
    p = _api.get_device_properties(0)
    return {"name": p.name, "gb": round(p.total_memory / 2**30, 1), "kind": KIND}


def card_gb(): return (card() or {}).get("gb", 0)
def empty_cache():
    if _api: _api.empty_cache()
def peak_gb(): return _api.max_memory_allocated() / 2**30 if _api else 0
def reset_peak():
    if _api: _api.reset_peak_memory_stats()


if KIND == "xpu":                                     # the Intel softmax fix (see above)
    _ls, _sm = torch.log_softmax, torch.softmax

    def log_softmax(x, dim=None, *a, dtype=None, **k):
        if not (torch.is_tensor(x) and x.device.type == "xpu"): return _ls(x, dim, *a, dtype=dtype, **k)
        if dtype is not None: x = x.to(dtype)
        dim = -1 if dim is None else dim
        return x - torch.logsumexp(x, dim=dim, keepdim=True)

    def softmax(x, dim=None, *a, dtype=None, **k):
        if not (torch.is_tensor(x) and x.device.type == "xpu"): return _sm(x, dim, *a, dtype=dtype, **k)
        return torch.exp(log_softmax(x, dim, dtype=dtype))

    torch.log_softmax = F.log_softmax = log_softmax
    torch.softmax = F.softmax = softmax
    torch.Tensor.log_softmax = lambda self, dim=None, *a, **k: log_softmax(self, dim, *a, **k)
    torch.Tensor.softmax = lambda self, dim=None, *a, **k: softmax(self, dim, *a, **k)
