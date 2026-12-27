use pyo3::exceptions::PyIOError;
use pyo3::prelude::*;
use sha2::{Digest, Sha256};
use std::fs::File;
use std::io::{BufReader, Read};
use std::path::Path;

#[pyfunction]
fn inspect_file(path: &str) -> PyResult<(u64, String)> {
    let file = File::open(Path::new(path))
        .map_err(|error| PyIOError::new_err(error.to_string()))?;
    let size_bytes = file
        .metadata()
        .map_err(|error| PyIOError::new_err(error.to_string()))?
        .len();

    let mut reader = BufReader::with_capacity(1024 * 1024, file);
    let mut hasher = Sha256::new();
    let mut buffer = [0_u8; 64 * 1024];

    loop {
        let count = reader
            .read(&mut buffer)
            .map_err(|error| PyIOError::new_err(error.to_string()))?;
        if count == 0 {
            break;
        }
        hasher.update(&buffer[..count]);
    }

    let digest = format!("{:x}", hasher.finalize());
    Ok((size_bytes, digest))
}

#[pymodule]
fn _native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(inspect_file, module)?)?;
    module.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}
