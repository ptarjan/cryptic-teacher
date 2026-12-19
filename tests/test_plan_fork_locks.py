"""plan_fork.run when another thread of the parent holds a lock at the fork: the child must not wait for a thread
the fork left behind, and a child that does hang says where before it is killed."""
import os
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import dir_cache
import plan_fork


class ForkedWithHeldLocks(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        patch = mock.patch.object(plan_fork, "DIR", Path(self.dir.name))
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_held_lock_is_let_go_before_the_fork(self):
        # The holder changes two fields under the lock; the child sees both, not one of them.
        ns = types.SimpleNamespace(lock=threading.RLock(), a=0, b=0)

        def holder():
            with ns.lock:
                ns.a = 1
                time.sleep(0.6)
                ns.b = 1
        threading.Thread(target=holder, daemon=True).start()
        time.sleep(0.1)

        def child():
            with ns.lock:
                return ns.a, ns.b
        self.assertEqual(plan_fork.run(child, [(ns, "lock")]), ("ok", (1, 1)))
        self.assertTrue(ns.lock.acquire(blocking=False))  # the parent's own copy is free again
        ns.lock.release()

    def test_a_lock_held_for_good_is_made_free_in_the_child(self):
        ns = types.SimpleNamespace(plain=threading.Lock(), reentrant=threading.RLock(), by_name={"x": threading.Lock()})
        stop = threading.Event()
        ready = threading.Barrier(4)

        def holder(lock):
            with lock:
                ready.wait()
                stop.wait(30)
        locks = [ns.plain, ns.reentrant, ns.by_name["x"]]
        for lk in locks:
            threading.Thread(target=holder, args=(lk,), daemon=True).start()
        ready.wait()
        self.addCleanup(stop.set)

        def child():
            for lk in locks:
                with lk:
                    pass
            return "free"
        with mock.patch.object(plan_fork, "LOCK_WAIT", 0.3):
            got = plan_fork.run(child, [(ns, "plain"), (ns, "reentrant"), (ns, "by_name")])
        self.assertEqual(got, ("ok", "free"))
        self.assertFalse(ns.plain.acquire(blocking=False))  # still the holder's in the parent

    def test_the_locks_of_the_repos_modules_are_found(self):
        found = {id(lk) for lk in plan_fork.module_locks()}
        for lk in (dir_cache._SHARED_LOCK, dir_cache._CONN_LOCK, dir_cache._THREADS_LOCK):
            self.assertIn(id(lk), found)

    def test_a_lock_in_a_dict_or_an_object_is_found_when_named(self):
        ns = types.SimpleNamespace(table={"s": threading.Lock()})
        self.assertEqual(plan_fork.module_locks([(ns, "table")]).count(ns.table["s"]), 1)

    def test_a_hung_child_writes_its_stacks_before_it_is_killed(self):
        stuck = threading.Lock()
        stuck.acquire()  # held by nobody that will ever let go, and not one run() is told of: the child waits for ever

        def child():
            stuck.acquire()
        log = os.path.join(self.dir.name, "log")
        saved = os.dup(2)
        fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
        os.dup2(fd, 2)
        try:
            with mock.patch.object(plan_fork, "TIMEOUT", 1.0), mock.patch.object(plan_fork, "say", lambda line: os.write(2, (line + "\n").encode())):
                status, why = plan_fork.run(child)
        finally:
            os.dup2(saved, 2)
            os.close(saved)
            os.close(fd)
        self.assertEqual(status, "failed")
        with open(log) as f:
            text = f.read()
        self.assertIn("hung", text)
        self.assertIn("in child", text)  # the child's own frame, from faulthandler
        self.assertIn("kernel waits", text)


if __name__ == "__main__":
    unittest.main()
