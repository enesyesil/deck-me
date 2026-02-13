use std::process::Command;
use tauri::Manager;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            if cfg!(debug_assertions) {
                app.handle().plugin(
                    tauri_plugin_log::Builder::default()
                        .level(log::LevelFilter::Info)
                        .build(),
                )?;
            }

            // Spawn the FastAPI backend as a child process
            let backend_dir = app
                .path()
                .resource_dir()
                .unwrap_or_default()
                .join("backend");

            // In development, use the backend from the monorepo
            let working_dir = if backend_dir.exists() {
                backend_dir
            } else {
                // Fallback to the monorepo path for development
                std::env::current_dir()
                    .unwrap_or_default()
                    .join("../../apps/backend")
            };

            log::info!("Starting backend from: {:?}", working_dir);

            // Try to spawn the backend
            match Command::new("python3")
                .args([
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8000",
                ])
                .current_dir(&working_dir)
                .spawn()
            {
                Ok(child) => {
                    log::info!("Backend started with PID: {}", child.id());
                    app.manage(BackendProcess(std::sync::Mutex::new(Some(child))));
                }
                Err(e) => {
                    log::warn!(
                        "Failed to auto-start backend: {}. \
                         Please start it manually: cd apps/backend && uv run uvicorn app.main:app",
                        e
                    );
                }
            }

            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Deck-Me")
        .run(|app, event| {
            if let tauri::RunEvent::ExitRequested { .. } = &event {
                // Kill the backend process on app exit
                if let Some(state) = app.try_state::<BackendProcess>() {
                    if let Ok(mut child) = state.0.lock() {
                        if let Some(ref mut proc) = *child {
                            let _ = proc.kill();
                            log::info!("Backend process terminated");
                        }
                    }
                }
            }
        });
}

/// Holds the backend child process so we can kill it on exit.
struct BackendProcess(std::sync::Mutex<Option<std::process::Child>>);
