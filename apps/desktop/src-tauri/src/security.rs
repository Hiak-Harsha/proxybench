use serde::Serialize;

#[derive(Serialize)]
pub struct HostStatus {
    pub host: &'static str,
    pub api_url: &'static str,
    pub platform: &'static str,
    pub loopback_only: bool,
}

#[tauri::command]
pub fn get_host_status() -> HostStatus {
    HostStatus {
        host: "nexus-tauri-host",
        api_url: "http://127.0.0.1:8765",
        platform: std::env::consts::OS,
        loopback_only: true,
    }
}
