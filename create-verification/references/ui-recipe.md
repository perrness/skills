# UI recipe example

Use the project's existing browser driver and local preview scripts. For
example, if a checkout already uses Playwright for its shopping-list UI,
reuse its browser installation, locators and headless test command. Confirm
the exact command, package manager and any browser or asset dependencies from
that checkout's documentation and CI.

| Setup field | Example to review for the actual project |
|---|---|
| Surface and drivers | UI with the existing Playwright suite |
| Prerequisites and build | Use the lockfile and the project's documented install and build commands |
| Data and start | Seed a synthetic list in a run-owned database and start the preview on loopback with a run-specific port |
| Readiness | Open the local app and wait with a bounded timeout for the shopping-list form and seeded item |
| Cleanup | Close the browser session and stop only the preview process and database created for the run. Retain the requested evidence. |

| Stable ID | Starting conditions and interaction | Visible outcome and check | Evidence |
|---|---|---|---|
| `add-list-item` | On a ready list, enter “Apples”, submit, and reload. | Exactly one “Apples” row remains visible after reload. Reuse the existing add-and-reload browser test as a named check. | `add-list-item/result.png`, `add-list-item/runner.log` |
| `reject-blank-item` | On a ready list, submit an empty input. | The form shows a required-field message and the visible list count stays unchanged. Reuse the existing validation browser test as a named check. | `reject-blank-item/result.png`, `reject-blank-item/runner.log` |

The first user's goal is to save a list item. The second user's goal is to
understand why an empty item cannot be saved. Map each journey's checked
command to the actual browser-test arguments in the project and keep both
journeys unverified until observed.
