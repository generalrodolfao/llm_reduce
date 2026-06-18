"""Generate PDF from llm-calculate-price-briefing.html using Playwright."""
import asyncio
from playwright.async_api import async_playwright

HTML_PATH = "/Users/rodolfo/projetos/artigos/llm-calculate-price-briefing.html"
PDF_PATH = "/Users/rodolfo/projetos/artigos/llm-calculate-price-briefing.pdf"


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(
            viewport={"width": 1920, "height": 1080},
            device_scale_factor=2,
        )

        await page.goto(f"file://{HTML_PATH}", wait_until="networkidle")
        await page.wait_for_function(
            "typeof Chart !== 'undefined' && document.getElementById('latencyChart')",
            timeout=10000
        )
        await asyncio.sleep(2)

        # Make all slides visible and add page breaks
        await page.evaluate("""
            const nav = document.querySelector('.nav-controls');
            if (nav) nav.remove();
            const progress = document.querySelector('.progress-bar');
            if (progress) progress.remove();

            // Remove any focus outlines from the PDF
            document.querySelectorAll('*').forEach(el => {
                el.style.outline = 'none';
                el.style.boxShadow = 'none';
            });

            function fitSlide(slide) {
                slide.style.opacity = '1';
                slide.style.visibility = 'visible';
                slide.style.position = 'relative';
                slide.style.width = '1920px';
                slide.style.height = '1080px';
                slide.style.breakAfter = 'page';
                slide.style.pageBreakAfter = 'always';
                slide.style.overflow = 'hidden';

                // Scale content if it overflows
                const content = slide.querySelector('.slide-content');
                if (!content) return;
                content.style.maxHeight = '';
                content.style.transform = 'none';
                // Force layout
                void slide.offsetHeight;
                if (slide.scrollHeight > 1080) {
                    const scale = 1080 / slide.scrollHeight;
                    content.style.transformOrigin = 'center top';
                    content.style.transform = 'scale(' + (scale * 0.98).toFixed(3) + ')';
                    content.style.maxHeight = (1080 / scale) + 'px';
                }
            }

            document.querySelectorAll('.slide').forEach(fitSlide);

            const deck = document.querySelector('.slide-deck');
            if (deck) {
                deck.style.maxWidth = 'none';
                deck.style.maxHeight = 'none';
                deck.style.position = 'relative';
                deck.style.overflow = 'visible';
            }

            document.body.style.overflow = 'visible';
            document.body.style.width = '1920px';
        """)

        await asyncio.sleep(1)

        await page.pdf(
            path=PDF_PATH,
            width="1920px",
            height="1080px",
            print_background=True,
            prefer_css_page_size=True,
        )

        print(f"PDF generated: {PDF_PATH}")
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
