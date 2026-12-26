"""A queue that runs OCR one receipt at a time, in a separate process.

PaddleOCR holds Python's global lock while it works, so running it inside the
API process froze every request. A second process keeps the API responsive.

OCR takes up to 3 minutes on CPU and uses a lot of memory, so uploads wait in a
queue. Job states and the OCR cache live in memory: they are lost on restart.
"""
import ctypes
import logging
import multiprocessing
import os
import queue
import sys
import threading
import uuid
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, field

from src import ocr
from src.evaluate import normalize_total
from src.extract import extract_currency, extract_fields
from src.extract_details import check_details, extract_details

log = logging.getLogger("fatoura.api")


def read_details(lines, total):
    """The detail fields plus the machine's warnings, or None if the readers fail."""
    try:
        details = extract_details(lines)
        details["warnings"] = [str(warning) for warning in check_details(details, normalize_total(total))]
        return details
    except Exception:  # the details are a bonus: the scan must still succeed
        log.exception("Reading the receipt details failed")
        return None


def _exit_with_parent():
    """Windows does not stop child processes when the API is killed, so watch for it."""
    parent = multiprocessing.parent_process()
    if parent:
        parent.join()
        os._exit(0)


def _setup_ocr_process():
    """Runs inside the OCR process: follow the API's lifetime, run at low priority."""
    threading.Thread(target=_exit_with_parent, daemon=True).start()
    if sys.platform == "win32":
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000)  # below normal


@dataclass
class Job:
    sha256: str
    file_name: str
    image_path: str  # the image OCR reads (first page for a PDF)
    page_count: int
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    status: str = "queued"  # queued -> processing -> done | error
    error: str | None = None
    fields: dict | None = None
    ocr_lines: list = field(default_factory=list)


class JobQueue:
    def __init__(self):
        self._jobs = {}   # job id -> Job
        self._cache = {}  # file sha256 -> OCR lines
        self._queue = queue.Queue()
        self._stopping = False
        self._pool = None  # the OCR process, created on first use
        self._thread = threading.Thread(target=self._work, name="ocr-worker", daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stopping = True
        self._queue.put(None)  # wakes the worker so it can exit
        self._thread.join(timeout=2)
        if self._pool:
            self._pool.shutdown(wait=False, cancel_futures=True)

    def _read(self, image_path):
        """OCR one image. FATOURA_OCR_INPROCESS=1 (tests) skips the second process."""
        if os.environ.get("FATOURA_OCR_INPROCESS") == "1":
            return ocr.run_ocr(image_path)
        if self._pool is None:
            self._pool = ProcessPoolExecutor(max_workers=1, initializer=_setup_ocr_process)
        try:
            return self._pool.submit(ocr.run_ocr, image_path).result()
        except BrokenProcessPool:
            self._pool = None  # the next receipt gets a fresh process
            raise

    def get(self, job_id):
        return self._jobs.get(job_id)

    def submit(self, job):
        """Register a job. A file already read before is finished immediately."""
        self._jobs[job.id] = job
        if job.sha256 in self._cache:
            self._finish(job, self._cache[job.sha256])
        else:
            self._queue.put(job)
        return job

    def _finish(self, job, lines):
        job.ocr_lines = lines
        fields = extract_fields(lines)
        job.fields = {**fields, "currency": extract_currency(lines),
                      "details": read_details(lines, fields.get("total"))}
        job.status = "done"  # set last: readers then see complete results

    def _work(self):
        while True:
            job = self._queue.get()
            if job is None or self._stopping:
                return
            job.status = "processing"
            try:
                lines = self._cache.get(job.sha256)
                if lines is None:  # the same file may have been queued twice
                    lines = self._read(job.image_path)
                    self._cache[job.sha256] = lines
                self._finish(job, lines)
            except Exception as error:  # one bad file must not kill the worker
                log.exception("OCR failed for job %s", job.id)
                job.error = f"Could not read this file ({type(error).__name__})."
                job.status = "error"
