mod backend;

use std::sync::Arc;
use tauri::Manager;

#[tauri::command]
fn backend_url(backend: tauri::State<'_, Arc<backend::Backend>>) -> Result<Option<String>, String> {
    backend.url()
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            app.manage(backend::Backend::launch());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![backend_url])
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { .. } = event {
                window.state::<Arc<backend::Backend>>().stop();
                window.app_handle().exit(0);
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building ChordScope")
        .run(|app, event| {
            if matches!(
                event,
                tauri::RunEvent::ExitRequested { .. } | tauri::RunEvent::Exit
            ) {
                app.state::<Arc<backend::Backend>>().stop();
            }
        });
}
