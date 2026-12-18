"""Progress from the local trainer and Trainime's preview renderer."""

import json
import re
import subprocess
import time

from image_dataset_train.atomic_json import atomic_json


class TrainingStopped(Exception):
    pass


def report(output, stage, message, step=0, total=0):
    if stage not in {"Stopped", "Complete", "Failed"} and (output / "stop.request").exists():
        raise TrainingStopped
    atomic_json(
        output / "progress.json", dict(stage=stage, message=message, step=step, total=total)
    )
    print(f"{stage}: {message}", flush=True)


def review(output, pairs, warning):
    selected = [p for p in pairs if not p["excluded"]]
    crops = sum(bool(item["crop"]) for item in selected)
    message = (
        f"{len(selected) - crops} originals and {crops} crops selected. "
        f"{len(pairs) - len(selected)} set aside. {warning}"
    )
    report(output, "Review", message)
    while not (output / "continue.request").is_file():
        if (output / "stop.request").exists():
            raise TrainingStopped
        time.sleep(0.35)


def watch(output, command, cwd, env, total=0):
    """Keep raw trainer output and relay progress even for carriage-return progress bars."""
    log = output / ("trainer.log" if total else "preview.log")
    with log.open("xb") as sink, log.open("rb") as source:
        with subprocess.Popen(
            command, cwd=cwd, env=env, stdout=sink, stderr=subprocess.STDOUT
        ) as worker:
            last, result = -1, None
            pending = b""
            try:
                while True:
                    finished = worker.poll() is not None
                    if not finished and (output / "stop.request").exists():
                        raise TrainingStopped
                    data = pending + source.read()
                    if total:
                        # A poll can split the trainer's current progress bar.
                        pending = data[-64:]
                        counts = re.findall(rb"(\d+)/" + str(total).encode() + rb"\s*\[", data)
                        if counts and int(counts[-1]) > last:
                            last = int(counts[-1])
                            report(
                                output,
                                "Training",
                                f"Learning from your images. Step {last:,} of {total:,}.",
                                last,
                                total,
                            )
                    else:
                        # Only parse whole events. Paths can contain multi-byte characters.
                        lines = data.split(b"\n")
                        if not finished:
                            pending = lines.pop()
                        for line in lines:
                            if not line.startswith(b"{"):
                                continue
                            try:
                                event = json.loads(line)
                            except ValueError:
                                continue
                            if "result" in event:
                                result = event["result"]
                            if "percent" in event and event["percent"] != last:
                                last = event["percent"]
                                report(
                                    output,
                                    "Preview",
                                    f"Comparing saved versions with the base model. {last}%",
                                    last,
                                    100,
                                )
                    if finished:
                        break
                    time.sleep(0.8)
            finally:
                if worker.poll() is None:
                    worker.terminate()
            if worker.returncode:
                last_lines = (
                    log.read_bytes()[-2048:].decode("utf-8", errors="replace").strip().splitlines()
                )
                detail = last_lines[-1][-300:] if last_lines else "Trainer stopped."
                raise RuntimeError(f"{detail} See {log}")
    return result
