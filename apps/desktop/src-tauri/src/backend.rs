use std::process::{Child, Command, Stdio};
use std::sync::Mutex;

pub struct BackendProcess(pub Mutex<Option<Child>>);

impl BackendProcess {
    pub fn start_if_available() -> Option<Child> {
        let cwd = std::env::current_dir().ok()?;
        let candidates = [
            cwd.join("services/api/.venv/Scripts/python.exe"),
            cwd.join("../../services/api/.venv/Scripts/python.exe"),
            cwd.join("../services/api/.venv/Scripts/python.exe"),
        ];

        let python = candidates.into_iter().find(|p| p.exists())?;
        let api_dir = python.parent()?.parent()?.parent()?;

        Command::new(&python)
            .args([
                "-m",
                "uvicorn",
                "nexus_api.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8765",
            ])
            .current_dir(api_dir)
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .ok()
    }

    pub fn stop(&self) {
        if let Ok(mut guard) = self.0.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}
