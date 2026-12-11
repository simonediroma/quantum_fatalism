# KDP Ready Pack — L'universo a minima energia

## Checks passed
- ✅ eBook cover — eBook cover 1600×2560 RGB
- ✅ eBook — EPUB structure, table of contents and text OK
- ✅ Interior — All 48 pages 5.5×8.5 in
- ✅ Interior — All fonts embedded
- ✅ Interior — Margins OK
- ✅ Cover — Cover 11.3581×8.75 in, spine 0.1081 in
- ✅ Cover — Cover fonts embedded

## Kindle eBook — Bookshelf → + Create → Kindle eBook
1. Details: copy title, subtitle, author, description, keywords, categories from metadata.json
2. AI-generated content (your declaration, your responsibility):
   - Text: AI-generated
   - Images: none
   - Translations: none
3. Content: ebook/book-kindle.epub + ebook/cover-ebook.jpg, then KDP online Previewer
   Delivery fee per copy (US, 70% royalty): $0.05 → $0.04

## Paperback — Bookshelf → + Create paperback (same book)
1. Print options: white paper, 5.5x8.5 in, no bleed, matte cover
2. Manuscript: print/interior.pdf (48 pages)
3. Cover: print/cover-paperback.pdf — 11.3581 × 8.75 in, spine 0.1081 in
4. Order a printed proof before publishing

## Check the cover yourself
- Make sure the front cover shows the title and the author exactly as in the listing: “L'universo a minima energia” by Simone Razzano. We check sizes and resolution, not what the art says.

## You decide on KDP (not in this pack)
- ISBN (paperback): the pack was built for the free KDP ISBN ("Independently published"); choose the same on KDP.
- Publishing territories and rights: worldwide rights if you own the copyright.
- KDP Select (eBook): 90 days exclusive to Amazon, in exchange for Kindle Unlimited and promotions.
- Reading age range: only for children's and young-adult books.
- Price: the list price and royalty plan (eBook 70% or 35%; paperback 60%, or 50% below $9.99): KDP shows the exact royalty for each marketplace.

## Optional extra checks
- Kindle Previewer (free, Amazon): open ebook/book-kindle.epub and page through it as a Kindle, tablet and phone.
- epubcheck (free, W3C): `java -jar epubcheck.jar ebook/book-kindle.epub` validates the EPUB.

KDP rules change: check the current values in the KDP Help pages before publishing.
