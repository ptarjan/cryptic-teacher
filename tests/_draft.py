"""One of annotate_check.STEPS run on an _ann file, as the check runs it: `step(name, path, pending)`."""
import annotate_check


def step(name, path, pending, data=annotate_check.DATA):
    """The ids the step `name` changed; for one that says what it did in several sentences, {what was done: [ids]}."""
    do = next(s for s in annotate_check.STEPS if s.name == name)
    done = do.run(annotate_check.Draft(path, pending, data))
    return done if isinstance(do.said, dict) else done.get(True, [])
