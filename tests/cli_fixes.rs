use std::process::Command;

const BIN: &str = env!("CARGO_BIN_EXE_game-opt-tool");

#[test]
fn lists_sourced_deus_ex_fixes_as_json() {
    let output = Command::new(BIN)
        .args(["fixes", "deus-ex", "--json"])
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let report: serde_json::Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(report["game"], "Deus Ex (2000)");
    let fixes = report["fixes"].as_array().unwrap();
    assert!(fixes.len() >= 3);
    for fix in fixes {
        assert!(fix["source"].as_str().unwrap().starts_with("https://"));
        assert!(!fix["verify"].as_str().unwrap().is_empty());
    }
}

#[test]
fn does_not_suggest_deus_ex_fixes_for_another_game() {
    let output = Command::new(BIN)
        .args(["fixes", "human-revolution"])
        .output()
        .unwrap();
    assert!(!output.status.success());
    assert!(String::from_utf8_lossy(&output.stderr).contains("No fix catalog"));
}
