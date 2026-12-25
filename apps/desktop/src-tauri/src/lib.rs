mod backend;
mod security;

use std::sync::Mutex;
use tauri::{Manager, RunEvent};

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let child = backend::BackendProcess::start_if_available();

    let app = tauri::Builder::default()
        .manage(backend::BackendProcess(Mutex::new(child)))
        .invoke_handler(tauri::generate_handler![security::get_host_status])
        .build(tauri::generate_context!())
        .expect("error while building NEXUS desktop application");

    app.run(|app_handle, event| {
        if let RunEvent::Exit = event {
            if let Some(state) = app_handle.try_state::<backend::BackendProcess>() {
                state.stop();
            }
        }
    });
}
