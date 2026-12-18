use std::{
    io::{BufRead, BufReader},
    process::{Child, Command, Stdio},
    sync::{mpsc, Arc, Mutex},
    thread,
    time::{Duration, Instant},
};

use serde::Deserialize;

pub struct Backend {
    child: Mutex<Option<Child>>,
    url: Mutex<Result<Option<String>, String>>,
}

#[derive(Deserialize)]
struct Ready {
    port: u16,
}

impl Backend {
    pub fn launch() -> Arc<Self> {
        let backend = Arc::new(Self {
            child: Mutex::new(None),
            url: Mutex::new(Ok(None)),
        });
        if let Err(error) = backend.start() {
            *backend.url.lock().unwrap() = Err(error);
        }
        backend
    }

    fn start(self: &Arc<Self>) -> Result<(), String> {
        let mut command = backend_command()?;
        command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x08000000); // CREATE_NO_WINDOW
        }
        let mut child = command
            .spawn()
            .map_err(|error| format!("Could not start the local API: {error}"))?;
        let stdout = child.stdout.take().ok_or("Missing API output pipe")?;
        *self.child.lock().unwrap() = Some(child);
        let (sender, receiver) = mpsc::channel();
        thread::spawn(move || {
            // Continue draining stdout after readiness so library output cannot block the API.
            for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                if let Ok(ready) = serde_json::from_str::<Ready>(&line) {
                    let _ = sender.send(ready.port);
                }
            }
        });
        let backend = Arc::clone(self);
        thread::spawn(move || {
            let result = receiver.recv_timeout(Duration::from_secs(60));
            let failed = result.is_err();
            *backend.url.lock().unwrap() = match result {
                Ok(port) if port != 0 => Ok(Some(format!("http://127.0.0.1:{port}"))),
                _ => Err("The local API did not become ready. Check the backend installation and restart ChordScope.".into()),
            };
            if failed {
                backend.stop();
            }
        });
        Ok(())
    }

    pub fn url(&self) -> Result<Option<String>, String> {
        if let Some(child) = self.child.lock().unwrap().as_mut() {
            if let Ok(Some(status)) = child.try_wait() {
                return Err(format!(
                    "The local API stopped ({status}). Restart ChordScope."
                ));
            }
        }
        self.url.lock().unwrap().clone()
    }

    pub fn stop(&self) {
        let Some(mut child) = self.child.lock().unwrap().take() else {
            return;
        };
        // Closing the private pipe requests graceful shutdown; no HTTP stop endpoint.
        drop(child.stdin.take());
        let deadline = Instant::now() + Duration::from_secs(10);
        loop {
            match child.try_wait() {
                Ok(Some(_)) => return,
                Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(50)),
                _ => break,
            }
        }
        let _ = child.kill();
        let _ = child.wait();
    }
}

impl Drop for Backend {
    fn drop(&mut self) {
        self.stop();
    }
}

fn backend_command() -> Result<Command, String> {
    if cfg!(debug_assertions) {
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../backend");
        let python = root.join(if cfg!(windows) {
            ".venv/Scripts/python.exe"
        } else {
            ".venv/bin/python"
        });
        if !python.is_file() {
            return Err("Backend environment is missing. Run make install first.".into());
        }
        let mut command = Command::new(python);
        command.current_dir(root).args(["-m", "app.desktop"]);
        Ok(command)
    } else {
        let executable = std::env::current_exe().map_err(|error| error.to_string())?;
        let binary = executable.with_file_name(if cfg!(windows) {
            "chordscope-api.exe"
        } else {
            "chordscope-api"
        });
        Ok(Command::new(binary))
    }
}
