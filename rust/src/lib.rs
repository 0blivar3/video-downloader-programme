use pyo3::exceptions::PyIOError;
use pyo3::prelude::*;
use rayon::prelude::*;
use sha2::{Digest, Sha256};
use std::fs::File;
use std::io::{BufReader, Read};
use std::path::Path;

fn inspect_path(path: &str) -> Result<(u64, String), String> {
    let file = File::open(Path::new(path)).map_err(|error| error.to_string())?;
    let size_bytes = file.metadata().map_err(|error| error.to_string())?.len();
    let mut reader = BufReader::with_capacity(1024 * 1024, file);
    let mut hasher = Sha256::new();
    let mut buffer = [0_u8; 64 * 1024];
    loop {
        let count = reader.read(&mut buffer).map_err(|error| error.to_string())?;
        if count == 0 { break; }
        hasher.update(&buffer[..count]);
    }
    Ok((size_bytes, format!("{:x}", hasher.finalize())))
}

#[pyfunction]
fn inspect_file(path: &str) -> PyResult<(u64, String)> {
    inspect_path(path).map_err(PyIOError::new_err)
}

#[pyfunction]
fn inspect_files(
    py: Python<'_>,
    paths: Vec<String>,
) -> Vec<(String, Option<u64>, Option<String>, Option<String>)> {
    py.allow_threads(|| {
        paths.par_iter().map(|path| match inspect_path(path) {
            Ok((size, digest)) => (path.clone(), Some(size), Some(digest), None),
            Err(error) => (path.clone(), None, None, Some(error)),
        }).collect()
    })
}

#[pymodule]
fn _native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(inspect_file, module)?)?;
    module.add_function(wrap_pyfunction!(inspect_files, module)?)?;
    module.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn hashes_empty_file() {
        let path = std::env::temp_dir().join(format!("vidra-empty-{}.tmp", std::process::id()));
        std::fs::write(&path, b"").unwrap();
        let (size, digest) = inspect_path(path.to_str().unwrap()).unwrap();
        let _ = std::fs::remove_file(&path);
        assert_eq!(size, 0);
        assert_eq!(digest, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    }
}
