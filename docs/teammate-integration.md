# Teammate integration

Create `Memory`, `Brain`, your controller adapter and `VoicePipeline` on one worker thread. Keep microphone reads, event consumption, brain calls, and every SQLite operation on that thread. External callbacks call the bounded, non-blocking `pipeline.post_event(event)`. When it returns `False`, the queue is full. Coalesce recognition updates and resend the latest stable identity. Avoid posting every camera frame.

| Producer | API | Behavior |
|---|---|---|
| Face recognition | `UserRecognized(stable_id)` or `UserRecognized(None)` | Selects a profile and may greet once per minute. `None` clears recognized identity. Use short ASCII IDs and reserve `default` for the standalone CLI |
| Gesture recognition | `GestureDetected("wave")` | Opens listening while idle. Configure `activation_gesture` for a different gesture |
| Capacitive touch | `TouchDetected()` | Opens listening while idle |
| OLED | `VoicePipeline(..., on_state=callback)` | Receives `IDLE`, `LISTENING`, `TRANSCRIBING`, `THINKING`, and `SPEAKING` changes. Queue updates in the callback if display I/O blocks |
| Motor or expression controller | `Controller.request(action: str) -> bool` | Returns `True` for acceptance. Report actual completion through the controller’s own feedback channel |

`run_microphone` consumes events between microphone frames and pauses capture for greetings. A profile change discards any incomplete captured turn. If your integration runs its own audio loop, pause capture before calling `process_event()` and resume after synchronous playback. Call `Brain.handle_event` directly only on the owner thread when integrating without the voice pipeline. Treat recognition as a profile hint. Access to the device or database requires separate protection. A recognized profile can hear its own reminders, including overdue ones. Guests lack access to stored facts, history, and reminders.

The allowlist is `look_left`, `look_right`, `look_center`, `stop`, `happy`, `sad`, `listening`, `thinking`, and `speaking`. The controller must reject unknown actions and enforce obstacle, table-edge, fall, motor limits, and emergency-stop interlocks at execution time. Acceptance confirms the request only. Rejection and exceptions produce a failure response. Wire the OLED to the state callback separately from motion.

To stop, halt event producers and stop the physical controller through its independent shutdown path. Exit the microphone loop, release streams, and close `Memory` on its owning thread. Keep a physical emergency stop available. Run `python sim_demo.py` to exercise switching, greeting, listening, rejected motion and accepted requests without devices.
