use anyhow::{bail, Result};
use serde::Serialize;

#[derive(Serialize)]
struct Fix {
    symptom: &'static str,
    experiment: &'static str,
    source: &'static str,
    verify: &'static str,
}

#[derive(Serialize)]
struct Catalog {
    game: &'static str,
    scope: &'static str,
    fixes: &'static [Fix],
}

const DEUS_EX: Catalog = Catalog {
    game: "Deus Ex (2000)",
    scope: "GOTY / 1.112fm. Community reports and test ideas; results on your setup are unverified.",
    fixes: &[
        Fix {
            symptom: "Freezes or stutter in gameplay and menus",
            experiment: "Test a frame cap of 120 FPS or lower with the current renderer. Change only the cap.",
            source: "https://www.pcgamingwiki.com/wiki/Deus_Ex#The_game_freezes_and_stutters_during_gameplay_and_menus",
            verify: "Replay the same save and menu transitions several times. Compare p99 frame time and check game speed and input feel.",
        },
        Fix {
            symptom: "Renderer glitches or uneven frame pacing",
            experiment: "In a separate game copy, compare Chris Dohnal's enhanced D3D9 or OpenGL renderer with the current renderer, one at a time.",
            source: "https://www.cwdohnal.com/utglr/",
            verify: "Use the same scene, cap and resolution. Check lighting, fog and UI, then compare repeated frame-time captures.",
        },
        Fix {
            symptom: "Widescreen framing or UI scaling issues",
            experiment: "Evaluate Kentie's Deus Exe launcher in a separate GOTY copy.",
            source: "https://kentie.net/article/dxguide/",
            verify: "Check the main menu, HUD and subtitles at your normal resolution and confirm an existing save loads.",
        },
        Fix {
            symptom: "Missing music on the final Hell's Kitchen visit",
            experiment: "Evaluate the Deus Ex Maps Patch separately from performance changes; it changes maps and can have tradeoffs.",
            source: "https://www.pcgamingwiki.com/wiki/Deus_Ex#Deus_Ex_Maps_Patch",
            verify: "Load the same late-game save in both copies and check the music and mission progression.",
        },
    ],
};

pub(crate) fn print(game: &str, json: bool) -> Result<()> {
    let catalog = match crate::config::normalize_game_name(game).as_str() {
        "deusex" | "deusex2000" => &DEUS_EX,
        _ => bail!("No fix catalog for {game:?}. Available: deus-ex (2000)."),
    };
    if json {
        println!("{}", serde_json::to_string_pretty(catalog)?);
    } else {
        println!("{} — Community fixes\n{}", catalog.game, catalog.scope);
        for fix in catalog.fixes {
            println!(
                "\n{}\n  Try: {}\n  Source: {}\n  Verify: {}",
                fix.symptom, fix.experiment, fix.source, fix.verify
            );
        }
    }
    Ok(())
}
