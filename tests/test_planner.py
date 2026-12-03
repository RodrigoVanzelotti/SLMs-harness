import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
PLANNER = ROOT / "projects/amazon-mvp/tools/planner"


def test_dynamic_page_reads_wait_for_pages_in_a_milestone(tmp_path):
    ts = os.environ.get("HARNESS_TYPESCRIPT") or str(ROOT / "projects/amazon-mvp/node_modules/typescript")
    if not shutil.which("node") or not Path(ts).exists():
        pytest.skip("needs Node.js and TypeScript")
    sources = {
        "apps/storefront/src/enabled.ts": "export function enabled() { return true; }",
        "apps/storefront/src/app/page.tsx": "export default function HomePage() { return null; }",
        "apps/storefront/src/app/one/page.tsx": "export default function OnePage() { return null; }",
        "apps/storefront/src/app/two/page.tsx": "export default function TwoPage() { return null; }",
        "apps/storefront/test/routes.spec.ts": """
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { it, expect } from 'vitest';
import { enabled } from '../src/enabled';
it('route', () => {
  expect(enabled()).toBe(true);
  const route = 'one';
  expect(readFileSync(join(process.cwd(), 'src', 'app', route, 'page.tsx'), 'utf8')).toContain('Page');
});
""",
    }
    for rel, text in sources.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    out = tmp_path / "extract.json"
    subprocess.run(["node", str(PLANNER / "extract.cjs"), str(tmp_path), str(out)],
                   env={**os.environ, "HARNESS_TYPESCRIPT": ts}, check=True, capture_output=True, timeout=60)
    result = json.loads(out.read_text())
    pages = {u["id"] for u in result["units"] if u["rel"].endswith("page.tsx")}
    assert len(pages) == 3 and pages <= set(result["milestones"][0]["after"])
    assert not result["splitFiles"]
    assert not result["cycles"]


def test_orders_oracle_uses_its_fixture_clock_and_keeps_assertions():
    adapt = runpy.run_path(str(PLANNER / "build_bundle.py"))["oracle_text"]
    text = "import { afterEach, describe, expect, it, vi } from 'vitest';\nconst NOW = new Date('2026-09-29T12:00:00Z');\nexpect(countText()).toBe('1 pedido feito em');\n"
    result = adapt("apps/storefront/test/orders.spec.ts", text)
    assert "vi.setSystemTime(NOW)" in result and "toFake: ['Date']" in result
    assert "vi.useRealTimers()" in result
    assert "expect(countText()).toBe('1 pedido feito em');" in result
    assert adapt("other.spec.ts", text) == text


def test_output_budgets_preserve_the_windows_baseline_on_linux():
    budget = runpy.run_path(str(PLANNER / "build_bundle.py"))["max_output_tokens"]
    assert budget("a\n" * 1000) == budget("a\r\n" * 1000) == 1280
