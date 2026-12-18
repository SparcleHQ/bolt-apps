# Rupiah invoice for WhatsApp

Type `;invoicewa`, fill in the customer, item, total, the amount spelled out in
Indonesian words (terbilang) and your payment details (bank/e-wallet or due
date), and get a WhatsApp-ready invoice message with the date filled in. For small shops in Indonesia that bill over WhatsApp. It saves
retyping the same invoice text and re-checking the amount in words on every sale.

## Example

Input fields: customer `Budi`, item `Kabel data USB-C 1m x2`, total `1.250.000`,
terbilang `satu juta dua ratus lima puluh ribu`.

Output:

```
Halo Budi, terima kasih sudah belanja di Toko Contoh.

*INVOICE INV-042*
Tanggal: 2026-12-17
Item: Kabel data USB-C 1m x2
Total: *Rp1.250.000*
Terbilang: satu juta dua ratus lima puluh ribu rupiah

Pembayaran: Transfer BCA 1234567890 a.n. Toko Contoh
Hubungi Toko Contoh kalau ada pertanyaan. Terima kasih!
```

## Permissions

Copies the finished invoice to your clipboard. Nothing leaves your device.
