"""FFmpeg screen: local convert, compress, and audio-conversion jobs."""

from __future__ import annotations

import contextlib
from pathlib import Path

from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Input,
    Select,
    SelectionList,
    Static,
    Tab,
    Tabs,
)
from textual.widgets.selection_list import Selection

from fetchy.core.ffmpeg_options import (
    H264_CRF_BY_QUALITY,
    MPEG4_QSCALE_BY_QUALITY,
    VP9_CRF_BY_QUALITY,
    build_ffmpeg_options,
    targets_for_operation,
)
from fetchy.core.time_range import TimeRangeError, format_time, parse_time_range
from fetchy.domain.enums import (
    FFmpegAudioQuality,
    FFmpegEncoding,
    FFmpegOperation,
    FFmpegQuality,
    FFmpegScale,
    FFmpegTarget,
    MediaJobState,
)
from fetchy.domain.errors import FFmpegError
from fetchy.domain.models import FFmpegJob
from fetchy.ui.formatting import format_bytes, format_duration
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.screens.file_picker import FilePickerScreen
from fetchy.ui.widgets.empty_state import EmptyState

_OPERATION_LABELS = {
    FFmpegOperation.CONVERT: "Convert container",
    FFmpegOperation.COMPRESS: "Compress video",
    FFmpegOperation.EXTRACT_AUDIO: "Audio converter",
}
_OPERATION_HELP = {
    FFmpegOperation.CONVERT: (
        "Changes the container. Copying is fast and lossless; re-encoding converts "
        "the codecs for compatibility."
    ),
    FFmpegOperation.COMPRESS: (
        "Re-encodes the video. The final size depends on the source and the selected quality."
    ),
    FFmpegOperation.EXTRACT_AUDIO: (
        "Extracts or converts the first audio track to a standalone audio file."
    ),
}
_QUALITY_LABELS = {
    FFmpegQuality.HIGH: "High quality",
    FFmpegQuality.BALANCED: "Balanced",
    FFmpegQuality.SMALL: "Small file",
}
_ENCODING_LABELS = {
    FFmpegEncoding.COPY: "Copy streams (no re-encode)",
    FFmpegEncoding.REENCODE: "Re-encode for compatibility",
}
_SCALE_LABELS = {
    FFmpegScale.ORIGINAL: "Original",
    FFmpegScale.UHD_2160: "2160p",
    FFmpegScale.QHD_1440: "1440p",
    FFmpegScale.FHD_1080: "1080p",
    FFmpegScale.HD_720: "720p",
    FFmpegScale.SD_480: "480p",
}
_AUDIO_QUALITY_LABELS = {
    FFmpegAudioQuality.HIGH: "High quality",
    FFmpegAudioQuality.BALANCED: "Balanced",
    FFmpegAudioQuality.SMALL: "Small file",
}
_TARGET_LABELS = {
    FFmpegTarget.MP4.value: "MP4",
    FFmpegTarget.MKV.value: "MKV",
    FFmpegTarget.MOV.value: "MOV",
    FFmpegTarget.WEBM.value: "WebM",
    FFmpegTarget.AVI.value: "AVI",
    FFmpegTarget.TS.value: "MPEG-TS",
    FFmpegTarget.MP3.value: "MP3",
    FFmpegTarget.M4A.value: "M4A",
    FFmpegTarget.AAC.value: "AAC",
    FFmpegTarget.OGG.value: "OGG",
    FFmpegTarget.OPUS.value: "Opus",
    FFmpegTarget.FLAC.value: "FLAC",
    FFmpegTarget.WAV.value: "WAV",
}
_VIDEO_STREAMS = {
    FFmpegTarget.MP4: "H.264 + AAC",
    FFmpegTarget.MKV: "H.264 + copied audio",
    FFmpegTarget.MOV: "H.264 + AAC",
    FFmpegTarget.WEBM: "VP9 + Opus",
    FFmpegTarget.AVI: "MPEG-4 + MP3",
    FFmpegTarget.TS: "H.264 + AAC",
}
_AUDIO_STREAMS = {
    FFmpegTarget.MP3: "MP3",
    FFmpegTarget.M4A: "AAC",
    FFmpegTarget.AAC: "AAC",
    FFmpegTarget.OGG: "Vorbis",
    FFmpegTarget.OPUS: "Opus",
    FFmpegTarget.FLAC: "FLAC (lossless)",
    FFmpegTarget.WAV: "PCM (uncompressed)",
}
_DEFAULT_TARGETS = {
    FFmpegOperation.CONVERT: FFmpegTarget.MP4,
    FFmpegOperation.COMPRESS: FFmpegTarget.MP4,
    FFmpegOperation.EXTRACT_AUDIO: FFmpegTarget.MP3,
}
_STATE_LABELS = {
    MediaJobState.QUEUED: "Queued",
    MediaJobState.RUNNING: "Running",
    MediaJobState.COMPLETED: "Completed",
    MediaJobState.FAILED: "Failed",
    MediaJobState.CANCELLED: "Cancelled",
}
_ACTIVE_STATES = {MediaJobState.QUEUED, MediaJobState.RUNNING}
_RETRYABLE_STATES = {MediaJobState.FAILED, MediaJobState.CANCELLED}
_FINISHED_STATES = {
    MediaJobState.COMPLETED,
    MediaJobState.FAILED,
    MediaJobState.CANCELLED,
}


class FFmpegScreen(FetchyScreen):
    """Form and job list for local ffmpeg operations."""

    NAV_ID = "ffmpeg"

    def __init__(self) -> None:
        super().__init__()
        self._selected_job_id: str | None = None
        self._known_job_ids: set[str] = set()
        self._target_by_operation = dict(_DEFAULT_TARGETS)
        self._files: list[Path] = []
        self._last_picker_dir = Path.home()

    def compose_contents(self) -> ComposeResult:
        t = self.t
        settings = self.fetchy_app.settings
        yield Static(t("FFmpeg tools"), classes="screen-title")

        yield Tabs(
            *(Tab(t(label), id=operation.value) for operation, label in _OPERATION_LABELS.items()),
            active=FFmpegOperation.CONVERT.value,
            id="ffmpeg-operation-tabs",
        )
        yield Static(
            t(_OPERATION_HELP[FFmpegOperation.CONVERT]),
            id="ffmpeg-operation-help",
            classes="muted",
        )

        yield Static(t("Input files"), classes="field-label")
        yield SelectionList[str](id="ffmpeg-inputs")
        with Horizontal(id="ffmpeg-input-actions"):
            yield Button(t("Add files..."), id="ffmpeg-add-files")
            yield Button(t("Remove selected"), id="ffmpeg-remove-files")
            yield Button(t("Clear"), id="ffmpeg-clear-files")
        yield Static("", id="ffmpeg-input-summary", classes="muted", markup=False)

        yield Static(t("Trim (optional)"), classes="field-label")
        with Horizontal(id="ffmpeg-trim-row"):
            yield Input(
                placeholder=t("Start, e.g. 00:30"),
                id="ffmpeg-trim-start",
                compact=True,
            )
            yield Input(
                placeholder=t("End, e.g. 01:45"),
                id="ffmpeg-trim-end",
                compact=True,
            )
        yield Static(
            t("Use mm:ss or hh:mm:ss. Copy mode cuts at the nearest keyframe."),
            classes="muted",
        )

        with Horizontal(id="ffmpeg-primary-row"):
            with Vertical(classes="field-column"):
                yield Static(t("Output format"), classes="field-label")
                yield Select(
                    self._target_options(FFmpegOperation.CONVERT),
                    allow_blank=False,
                    value=FFmpegTarget.MP4.value,
                    id="ffmpeg-target",
                    compact=True,
                )
            with Vertical(id="ffmpeg-encoding-column", classes="field-column"):
                yield Static(t("Encoding"), classes="field-label")
                yield Select(
                    [(t(label), value.value) for value, label in _ENCODING_LABELS.items()],
                    allow_blank=False,
                    value=FFmpegEncoding.COPY.value,
                    id="ffmpeg-encoding",
                    compact=True,
                )

        with Horizontal(id="ffmpeg-video-row"):
            with Vertical(id="ffmpeg-quality-column", classes="field-column"):
                yield Static(t("Compression quality"), classes="field-label")
                yield Select(
                    [(t(label), quality.value) for quality, label in _QUALITY_LABELS.items()],
                    allow_blank=False,
                    value=FFmpegQuality.BALANCED.value,
                    id="ffmpeg-quality",
                    compact=True,
                )
            with Vertical(id="ffmpeg-scale-column", classes="field-column"):
                yield Static(t("Resolution"), classes="field-label")
                yield Select(
                    [(t(label), scale.value) for scale, label in _SCALE_LABELS.items()],
                    allow_blank=False,
                    value=FFmpegScale.ORIGINAL.value,
                    id="ffmpeg-scale",
                    compact=True,
                )

        with Vertical(id="ffmpeg-audio-quality-column"):
            yield Static(t("Audio quality"), classes="field-label")
            yield Select(
                [(t(label), quality.value) for quality, label in _AUDIO_QUALITY_LABELS.items()],
                allow_blank=False,
                value=FFmpegAudioQuality.BALANCED.value,
                id="ffmpeg-audio-quality",
                compact=True,
            )

        yield Static(t("Output folder"), classes="field-label")
        yield Input(
            value=str(settings.download_directory),
            id="ffmpeg-output-folder",
            compact=True,
        )
        yield Static(t("Output name (without extension)"), classes="field-label")
        yield Input(
            placeholder=t("Same as the source name"),
            id="ffmpeg-output-name",
            compact=True,
        )
        yield Checkbox(
            t("Overwrite existing output file"),
            id="ffmpeg-overwrite",
        )

        yield Static(t("Output preview"), classes="field-label")
        yield Static("", id="ffmpeg-preview", markup=False)

        with Horizontal(id="ffmpeg-actions"):
            yield Button(t("Start job"), id="ffmpeg-start", variant="primary")
            yield Button(t("Cancel job"), id="ffmpeg-cancel")
            yield Button(t("Retry job"), id="ffmpeg-retry")
            yield Button(t("Clear finished"), id="ffmpeg-clear")

        yield Static("", id="ffmpeg-status", classes="muted", markup=False)

        yield Static(t("Jobs"), classes="section-title")
        yield EmptyState(
            t("No ffmpeg jobs yet"),
            t("Jobs you start will appear here with progress and status."),
            t("The source file is never modified."),
            id="ffmpeg-empty",
        )
        yield DataTable(id="ffmpeg-jobs-table", cursor_type="row")
        yield Static("", id="ffmpeg-job-details", classes="muted", markup=False)

    def on_mount(self) -> None:
        table = self.query_one("#ffmpeg-jobs-table", DataTable)
        table.add_column(self.t("File"), key="file")
        table.add_column(self.t("Operation"), key="operation")
        table.add_column(self.t("State"), key="state")
        table.add_column(self.t("Progress"), key="progress")
        self._set_job_buttons()
        self._sync_operation(FFmpegOperation.CONVERT)
        self.watch(
            self.fetchy_app,
            "ffmpeg_jobs_snapshot",
            self._on_jobs_changed,
            init=False,
        )
        self._render_jobs(self.fetchy_app.ffmpeg_jobs_snapshot)
        self._update_input_summary()

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self._render_jobs(self.fetchy_app.ffmpeg_jobs_snapshot)

    def on_tabs_tab_activated(self, event: Tabs.TabActivated) -> None:
        tab_id = event.tab.id
        if tab_id is None:
            return
        try:
            operation = FFmpegOperation(tab_id)
        except ValueError:
            return
        self._sync_operation(operation)

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "ffmpeg-target":
            value = event.value
            if isinstance(value, str):
                with contextlib.suppress(ValueError):
                    self._target_by_operation[self._current_operation()] = FFmpegTarget(value)
            self._refresh_preview()
        elif event.select.id == "ffmpeg-encoding":
            self._sync_option_visibility()
            self._refresh_preview()
        elif event.select.id in {"ffmpeg-quality", "ffmpeg-scale", "ffmpeg-audio-quality"}:
            self._refresh_preview()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id in {
            "ffmpeg-output-folder",
            "ffmpeg-output-name",
            "ffmpeg-trim-start",
            "ffmpeg-trim-end",
        }:
            self._refresh_preview()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "ffmpeg-overwrite":
            self._refresh_preview()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        value = event.row_key.value
        if value is not None:
            self._selected_job_id = value
            self._render_selected_job()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ffmpeg-add-files":
            self._open_picker()
        elif event.button.id == "ffmpeg-remove-files":
            self._remove_selected_files()
        elif event.button.id == "ffmpeg-clear-files":
            self._files.clear()
            self._rebuild_inputs()
        elif event.button.id == "ffmpeg-start":
            self._start_jobs()
        elif event.button.id == "ffmpeg-cancel":
            await self._cancel_selected_job()
        elif event.button.id == "ffmpeg-retry":
            self._retry_selected_job()
        elif event.button.id == "ffmpeg-clear":
            self.fetchy_app.clear_finished_ffmpeg_jobs()
            self._render_jobs(self.fetchy_app.ffmpeg_jobs_snapshot)

    def add_input_files(self, paths: tuple[Path, ...] | list[Path]) -> None:
        """Add files to the batch input list, de-duplicating resolved paths."""
        existing = {str(path) for path in self._files}
        for path in paths:
            try:
                resolved = path.expanduser().resolve()
            except OSError:
                continue
            if resolved.is_file() and str(resolved) not in existing:
                self._files.append(resolved)
                existing.add(str(resolved))
        if self._files:
            self._last_picker_dir = self._files[-1].parent
        self._rebuild_inputs()

    def _open_picker(self) -> None:
        self.app.push_screen(
            FilePickerScreen(
                self._last_picker_dir,
                self.fetchy_app.translator,
            ),
            self._on_files_picked,
        )

    def _on_files_picked(self, files: tuple[Path, ...] | None) -> None:
        if files:
            self.add_input_files(files)

    def _remove_selected_files(self) -> None:
        selection_list = self.query_one("#ffmpeg-inputs", SelectionList)
        selected = set(selection_list.selected)
        self._files = [path for path in self._files if str(path) not in selected]
        self._rebuild_inputs()

    def _rebuild_inputs(self) -> None:
        selection_list = self.query_one("#ffmpeg-inputs", SelectionList)
        selection_list.clear_options()
        if self._files:
            selection_list.add_options([Selection(str(path), str(path)) for path in self._files])
        self._update_input_summary()

    def _update_input_summary(self) -> None:
        total_size = 0
        for path in self._files:
            with contextlib.suppress(OSError):
                total_size += path.stat().st_size
        count = len(self._files)
        if count:
            summary = self.t(
                "{count} files selected · {size}",
                count=count,
                size=format_bytes(total_size),
            )
        else:
            summary = self.t("No input files selected.")
        self.query_one("#ffmpeg-input-summary", Static).update(summary)

        output_name = self.query_one("#ffmpeg-output-name", Input)
        output_name.disabled = count > 1
        output_name.placeholder = (
            self.t("Per source file") if count > 1 else self.t("Same as the source name")
        )
        start = self.query_one("#ffmpeg-start", Button)
        start.disabled = count == 0
        label = self.t("Start job")
        start.label = f"{label} ({count})" if count > 1 else label
        self._refresh_preview()

    def _current_operation(self) -> FFmpegOperation:
        tabs = self.query_one("#ffmpeg-operation-tabs", Tabs)
        try:
            return FFmpegOperation(tabs.active)
        except ValueError:
            return FFmpegOperation.CONVERT

    def _encoding(self) -> FFmpegEncoding:
        value = self.query_one("#ffmpeg-encoding", Select).value
        if isinstance(value, str):
            with contextlib.suppress(ValueError):
                return FFmpegEncoding(value)
        return FFmpegEncoding.COPY

    def _quality(self) -> FFmpegQuality:
        value = self.query_one("#ffmpeg-quality", Select).value
        if isinstance(value, str):
            with contextlib.suppress(ValueError):
                return FFmpegQuality(value)
        return FFmpegQuality.BALANCED

    def _scale(self) -> FFmpegScale:
        value = self.query_one("#ffmpeg-scale", Select).value
        if isinstance(value, str):
            with contextlib.suppress(ValueError):
                return FFmpegScale(value)
        return FFmpegScale.ORIGINAL

    def _audio_quality(self) -> FFmpegAudioQuality:
        value = self.query_one("#ffmpeg-audio-quality", Select).value
        if isinstance(value, str):
            with contextlib.suppress(ValueError):
                return FFmpegAudioQuality(value)
        return FFmpegAudioQuality.BALANCED

    def _requires_reencode(self) -> bool:
        operation = self._current_operation()
        return operation is FFmpegOperation.COMPRESS or (
            operation is FFmpegOperation.CONVERT and self._encoding() is FFmpegEncoding.REENCODE
        )

    def _sync_operation(self, operation: FFmpegOperation) -> None:
        target_select = self.query_one("#ffmpeg-target", Select)
        target_select.set_options(self._target_options(operation))
        remembered = self._target_by_operation[operation]
        target_select.value = remembered.value
        self.query_one("#ffmpeg-operation-help", Static).update(self.t(_OPERATION_HELP[operation]))
        self._sync_option_visibility()
        self._refresh_preview()

    def _sync_option_visibility(self) -> None:
        operation = self._current_operation()
        requires_reencode = self._requires_reencode()
        self.query_one("#ffmpeg-encoding-column").display = operation is FFmpegOperation.CONVERT
        self.query_one("#ffmpeg-quality-column").display = requires_reencode
        self.query_one("#ffmpeg-scale-column").display = requires_reencode
        self.query_one("#ffmpeg-audio-quality-column").display = (
            operation is FFmpegOperation.EXTRACT_AUDIO
        )

    def _target_options(self, operation: FFmpegOperation) -> list[tuple[str, str]]:
        return [
            (self.t(_TARGET_LABELS[target.value]), target.value)
            for target in targets_for_operation(operation)
        ]

    def _start_jobs(self) -> None:
        if not self._files:
            self._show_error(
                FFmpegError(
                    self.t("Choose at least one input file."),
                    suggestion=self.t("Use Add files... to choose media files."),
                )
            )
            return
        operation = self._current_operation()
        input_ids = self._select_value("#ffmpeg-target")
        encoding = self._encoding().value
        quality = self._select_value("#ffmpeg-quality")
        scale = self._select_value("#ffmpeg-scale")
        audio_quality = self._select_value("#ffmpeg-audio-quality")
        trim_start = self.query_one("#ffmpeg-trim-start", Input).value
        trim_end = self.query_one("#ffmpeg-trim-end", Input).value
        overwrite = self.query_one("#ffmpeg-overwrite", Checkbox).value
        output_name = (
            self.query_one("#ffmpeg-output-name", Input).value if len(self._files) == 1 else ""
        )
        output_directory = self.query_one("#ffmpeg-output-folder", Input).value
        options = []
        for source in self._files:
            try:
                options.append(
                    build_ffmpeg_options(
                        operation=operation.value,
                        input_path=str(source),
                        output_directory=output_directory,
                        output_name=output_name,
                        target=input_ids,
                        quality=quality,
                        encoding=encoding,
                        scale=scale,
                        audio_quality=audio_quality,
                        trim_start=trim_start,
                        trim_end=trim_end,
                        overwrite=overwrite,
                    )
                )
            except FFmpegError as exc:
                message = f"{source.name}: {exc.summary}"
                self._show_error(FFmpegError(message, suggestion=exc.suggestion, detail=exc.detail))
                return
        outputs = {option.output_path for option in options}
        if len(outputs) != len(options):
            self._show_error(
                FFmpegError(
                    self.t("Two selected files would write the same output file."),
                    suggestion=self.t("Remove one of the files or choose a different operation."),
                )
            )
            return
        try:
            jobs = self.fetchy_app.start_ffmpeg_jobs(options)
        except FFmpegError as exc:
            self._show_error(exc)
            return
        self._selected_job_id = jobs[0].id
        self._set_status(
            self.t("Queued {count} file(s).", count=len(jobs)),
            error=False,
        )
        self._render_jobs(self.fetchy_app.ffmpeg_jobs_snapshot)

    async def _cancel_selected_job(self) -> None:
        job = self._selected_job()
        if job is None or job.state not in _ACTIVE_STATES:
            return
        try:
            await self.fetchy_app.cancel_ffmpeg_job(job.id)
        except FFmpegError as exc:
            self._show_error(exc)

    def _retry_selected_job(self) -> None:
        job = self._selected_job()
        if job is None or job.state not in _RETRYABLE_STATES:
            return
        try:
            retried = self.fetchy_app.retry_ffmpeg_job(job.id)
        except FFmpegError as exc:
            self._show_error(exc)
            return
        self._selected_job_id = retried.id
        self._render_jobs(self.fetchy_app.ffmpeg_jobs_snapshot)

    def _on_jobs_changed(self, old: tuple[FFmpegJob, ...], new: tuple[FFmpegJob, ...]) -> None:
        self._render_jobs(new)

    def _selected_job(self) -> FFmpegJob | None:
        if self._selected_job_id is None:
            return None
        for job in self.fetchy_app.ffmpeg_jobs_snapshot:
            if job.id == self._selected_job_id:
                return job
        return None

    def _render_jobs(self, jobs: tuple[FFmpegJob, ...]) -> None:
        empty = self.query_one("#ffmpeg-empty", EmptyState)
        table = self.query_one("#ffmpeg-jobs-table", DataTable)

        job_ids = {job.id for job in jobs}
        for removed_id in self._known_job_ids - job_ids:
            table.remove_row(removed_id)
            self._known_job_ids.discard(removed_id)

        empty.display = not jobs
        table.display = bool(jobs)
        if not jobs:
            self._selected_job_id = None
            self.query_one("#ffmpeg-job-details", Static).update("")
            self._set_job_buttons()
            return

        for job in jobs:
            if job.id not in self._known_job_ids:
                table.add_row(
                    self._job_file(job),
                    self._job_operation(job),
                    self.t(_STATE_LABELS[job.state]),
                    self._job_progress(job),
                    key=job.id,
                )
                self._known_job_ids.add(job.id)
            else:
                table.update_cell(job.id, "file", self._job_file(job))
                table.update_cell(job.id, "operation", self._job_operation(job))
                table.update_cell(job.id, "state", self.t(_STATE_LABELS[job.state]))
                table.update_cell(job.id, "progress", self._job_progress(job))

        if self._selected_job_id not in job_ids:
            self._selected_job_id = jobs[0].id
            table.move_cursor(row=0)
        self._render_selected_job()

    def _render_selected_job(self) -> None:
        job = self._selected_job()
        if job is None:
            return
        lines = [self.t("Source: {path}", path=job.options.input_path)]
        if job.state is MediaJobState.COMPLETED:
            lines.append(self.t("Saved to: {path}", path=job.output_path))
        else:
            lines.append(self.t("Output: {path}", path=job.options.output_path))
        if job.state is MediaJobState.RUNNING:
            progress = job.progress
            if progress is not None:
                parts: list[str] = []
                if progress.percent is not None:
                    parts.append(f"{progress.percent:.1f}%")
                if progress.processed_seconds is not None:
                    processed = format_duration(progress.processed_seconds)
                    if progress.total_seconds is not None:
                        total = format_duration(progress.total_seconds)
                        parts.append(
                            self.t("{processed} of {total}", processed=processed, total=total)
                        )
                    else:
                        parts.append(processed)
                if progress.speed_ratio is not None:
                    parts.append(self.t("{speed}x", speed=f"{progress.speed_ratio:.2f}"))
                if parts:
                    lines.append("  |  ".join(parts))
        elif job.state is MediaJobState.CANCELLED:
            lines.append(self.t("Cancelled."))
        elif job.state is MediaJobState.FAILED:
            error = job.error_summary or self.t("The ffmpeg operation failed.")
            if job.error_detail:
                error += f"\n({job.error_detail[:240]})"
            if job.error_suggestion:
                error += f"\n{job.error_suggestion}"
            lines.append(error)
        if job.state is MediaJobState.COMPLETED and job.output_path is not None:
            try:
                if job.output_path.is_file():
                    lines.append(
                        self.t(
                            "Size: {size}",
                            size=format_bytes(job.output_path.stat().st_size),
                        )
                    )
            except OSError:
                pass
        self.query_one("#ffmpeg-job-details", Static).update("\n".join(lines))
        self._set_job_buttons()

    def _set_job_buttons(self) -> None:
        job = self._selected_job()
        self.query_one("#ffmpeg-cancel", Button).disabled = (
            job is None or job.state not in _ACTIVE_STATES
        )
        self.query_one("#ffmpeg-retry", Button).disabled = (
            job is None or job.state not in _RETRYABLE_STATES
        )
        self.query_one("#ffmpeg-clear", Button).disabled = not any(
            candidate.state in _FINISHED_STATES
            for candidate in self.fetchy_app.ffmpeg_jobs_snapshot
        )

    def _job_file(self, job: FFmpegJob) -> str:
        name = job.options.input_path.name
        return name if len(name) <= 40 else f"{name[:39]}…"

    def _job_operation(self, job: FFmpegJob) -> str:
        return self.t(_OPERATION_LABELS[job.options.operation])

    def _job_progress(self, job: FFmpegJob) -> str:
        if job.progress is not None and job.progress.percent is not None:
            return f"{job.progress.percent:.0f}%"
        if job.state is MediaJobState.RUNNING:
            return "..."
        return ""

    def _select_value(self, selector: str) -> str:
        value = self.query_one(selector, Select).value
        if not isinstance(value, str):
            raise FFmpegError("Choose every ffmpeg option.")
        return value

    def _refresh_preview(self) -> None:
        preview = self.query_one("#ffmpeg-preview", Static)
        preview.update("\n".join(self._preview_lines()))

    def _preview_lines(self) -> list[str]:
        t = self.t
        operation = self._current_operation()
        encoding = self._encoding()
        target_value = self.query_one("#ffmpeg-target", Select).value
        if not isinstance(target_value, str):
            return [t("Choose an output format.")]
        try:
            target = FFmpegTarget(target_value)
        except ValueError:
            return [t("Choose an output format.")]

        lines: list[str] = []
        lines.append(t("Format: {format}", format=t(_TARGET_LABELS[target.value])))
        if operation is FFmpegOperation.EXTRACT_AUDIO:
            lines.append(t("Streams: {streams}", streams=t(_AUDIO_STREAMS[target])))
            audio_quality = self._audio_quality()
            lines.append(
                t(
                    "Audio quality: {quality}",
                    quality=t(_AUDIO_QUALITY_LABELS[audio_quality]),
                )
            )
        elif operation is FFmpegOperation.CONVERT and encoding is FFmpegEncoding.COPY:
            lines.append(t("Streams: {streams}", streams=t("Copied from the source")))
        else:
            lines.append(t("Streams: {streams}", streams=t(_VIDEO_STREAMS[target])))
            quality = self._quality()
            if target is FFmpegTarget.AVI:
                lines.append(
                    t(
                        "Quality: {quality} (q:v {value})",
                        quality=t(_QUALITY_LABELS[quality]),
                        value=MPEG4_QSCALE_BY_QUALITY[quality],
                    )
                )
            else:
                crf_map = VP9_CRF_BY_QUALITY if target is FFmpegTarget.WEBM else H264_CRF_BY_QUALITY
                lines.append(
                    t(
                        "Compression: {quality} (CRF {crf})",
                        quality=t(_QUALITY_LABELS[quality]),
                        crf=crf_map[quality],
                    )
                )
            lines.append(
                t(
                    "Resolution: {resolution}",
                    resolution=t(_SCALE_LABELS[self._scale()]),
                )
            )
        trim_line = self._trim_line()
        if trim_line is not None:
            lines.append(trim_line)

        if not self._files:
            lines.append(t("Choose input files to see the output path."))
            return lines

        folder_value = self.query_one("#ffmpeg-output-folder", Input).value.strip()
        folder = Path(folder_value).expanduser() if folder_value else None
        if folder is None:
            lines.append(t("Choose an output folder."))
            return lines

        if len(self._files) == 1:
            source = self._files[0]
            lines.extend(self._single_preview(source, folder, target, operation))
            return lines

        lines.append(t("Files: {count}", count=len(self._files)))
        lines.append(t("Output folder: {path}", path=folder))
        lines.append(t("Output pattern: <source name>.{ext}", ext=target.value))
        total_size = 0
        existing_outputs = 0
        outputs: list[Path] = []
        for source in self._files:
            with contextlib.suppress(OSError):
                total_size += source.stat().st_size
            output = self._output_for(source, folder, target, "")
            outputs.append(output)
            if output.exists():
                existing_outputs += 1
        lines.append(t("Source size: {size}", size=format_bytes(total_size)))
        if len(set(outputs)) != len(outputs):
            lines.append(t("Some selected files would write the same output file."))
        self._append_expectation(lines, operation)
        if existing_outputs:
            if self.query_one("#ffmpeg-overwrite", Checkbox).value:
                lines.append(
                    t(
                        "{count} existing outputs will be replaced.",
                        count=existing_outputs,
                    )
                )
            else:
                lines.append(
                    t(
                        "{count} existing outputs will not be overwritten.",
                        count=existing_outputs,
                    )
                )
        return lines

    def _single_preview(
        self,
        source: Path,
        folder: Path,
        target: FFmpegTarget,
        operation: FFmpegOperation,
    ) -> list[str]:
        t = self.t
        lines: list[str] = []
        name = self.query_one("#ffmpeg-output-name", Input).value
        output = self._output_for(source, folder, target, name)
        lines.append(t("Output: {path}", path=output))
        if source.is_file():
            with contextlib.suppress(OSError):
                lines.append(t("Source size: {size}", size=format_bytes(source.stat().st_size)))
        else:
            lines.append(t("The input file does not exist."))
        self._append_expectation(lines, operation)
        if output.exists():
            if self.query_one("#ffmpeg-overwrite", Checkbox).value:
                lines.append(t("Existing output will be replaced."))
            else:
                lines.append(t("Existing output will not be overwritten."))
        return lines

    def _output_for(
        self,
        source: Path,
        folder: Path,
        target: FFmpegTarget,
        raw_name: str,
    ) -> Path:
        name = raw_name.strip() or source.stem
        suffix = f".{target.value}"
        if name.lower().endswith(suffix):
            name = name[: -len(suffix)].rstrip()
        return folder / f"{name}{suffix}"

    def _append_expectation(self, lines: list[str], operation: FFmpegOperation) -> None:
        if operation is FFmpegOperation.EXTRACT_AUDIO:
            lines.append(self.t("The final size depends on the codec and bitrate."))
        elif self._requires_reencode():
            lines.append(self.t("The final size depends on the source and the selected quality."))
        else:
            lines.append(self.t("Streams are copied; the output size is close to the source."))

    def _trim_line(self) -> str | None:
        start_raw = self.query_one("#ffmpeg-trim-start", Input).value
        end_raw = self.query_one("#ffmpeg-trim-end", Input).value
        if not start_raw.strip() and not end_raw.strip():
            return None
        try:
            time_range = parse_time_range(start_raw, end_raw)
        except TimeRangeError:
            return self.t("Trim times are invalid.")
        if time_range is None:
            return None
        if time_range.start_seconds is not None and time_range.end_seconds is not None:
            return self.t(
                "Trim: {start} to {end} ({duration})",
                start=format_time(time_range.start_seconds),
                end=format_time(time_range.end_seconds),
                duration=format_duration(time_range.duration_seconds),
            )
        if time_range.start_seconds is not None:
            return self.t(
                "Trim: from {start}",
                start=format_time(time_range.start_seconds),
            )
        return self.t(
            "Trim: to {end}",
            end=format_time(time_range.end_seconds or 0.0),
        )

    def _show_error(self, error: FFmpegError) -> None:
        message = error.summary
        if error.suggestion:
            message += f"\n{error.suggestion}"
        self._set_status(message, error=True)

    def _set_status(self, message: str, *, error: bool) -> None:
        status = self.query_one("#ffmpeg-status", Static)
        status.update(message)
        status.set_class(error, "inspect-error")
