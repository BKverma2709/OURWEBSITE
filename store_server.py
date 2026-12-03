import json
import logging
import os
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.environ.get("RBVERMAS_DB_PATH", BASE_DIR / "store.sqlite3"))
MAX_REQUEST_BYTES = 16_384

PRODUCTS = (
    {
        "id": 1,
        "name": "RB Royal Chronograph Gold Watch",
        "category": "Watches",
        "price": 4999,
        "oldPrice": 6999,
        "badge": "Best Seller",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1524592094714-0f0654e20314?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 2,
        "name": "Velvet & Gold Tailored Blazer",
        "category": "Fashion",
        "price": 3899,
        "oldPrice": 5499,
        "badge": "New Arrival",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 3,
        "name": "Signature Leather Executive Bag",
        "category": "Accessories",
        "price": 2799,
        "oldPrice": 3999,
        "badge": "Trending",
        "rating": "★★★★☆ (4.7)",
        "image": "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 4,
        "name": "Noir & Gold Marble Scented Candle Set",
        "category": "Home Decor",
        "price": 1299,
        "oldPrice": 1899,
        "badge": "Gift Pick",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1602874801007-bd458bb1b8b6?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 5,
        "name": "Classic Aviator Gold-Frame Sunglasses",
        "category": "Accessories",
        "price": 1599,
        "oldPrice": 2499,
        "badge": "20% Off",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 6,
        "name": "Midnight Silk Evening Gown",
        "category": "Fashion",
        "price": 4499,
        "oldPrice": 6200,
        "badge": "Luxury Edit",
        "rating": "★★★★★ (5.0)",
        "image": "https://images.unsplash.com/photo-1566174053879-31528523f8ae?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 7,
        "name": "Minimalist Sapphirine Dress Watch",
        "category": "Watches",
        "price": 3499,
        "oldPrice": 4999,
        "badge": "Limited",
        "rating": "★★★★☆ (4.7)",
        "image": "https://images.unsplash.com/photo-1522312346375-d1a52e2b99b3?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 8,
        "name": "Handcrafted Brass & Marble Vase",
        "category": "Home Decor",
        "price": 1999,
        "oldPrice": 2799,
        "badge": "Artisan",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1581783898377-1c85bf937427?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 9,
        "name": "Samsung 55-inch 4K Smart LED TV",
        "category": "Electronics",
        "price": 44999,
        "oldPrice": 59999,
        "badge": "Top Deal",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1593359677879-a4bb92f829d1?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 10,
        "name": "Apple iPhone 15 128GB",
        "category": "Electronics",
        "price": 69999,
        "oldPrice": 79900,
        "badge": "Bestseller",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1695048133142-1a20484d2569?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 11,
        "name": "Sony WH-1000XM5 Wireless Headphones",
        "category": "Electronics",
        "price": 24990,
        "oldPrice": 29990,
        "badge": "Limited Deal",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 12,
        "name": "Lenovo IdeaPad Slim 3 Laptop",
        "category": "Electronics",
        "price": 42990,
        "oldPrice": 56990,
        "badge": "Great Savings",
        "rating": "★★★★☆ (4.6)",
        "image": "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 13,
        "name": "boAt Airdopes Wireless Earbuds",
        "category": "Electronics",
        "price": 1499,
        "oldPrice": 2999,
        "badge": "50% Off",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1606220945770-b5b6c2c55bf1?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 14,
        "name": "Samsung Galaxy Tab S9",
        "category": "Electronics",
        "price": 54999,
        "oldPrice": 65999,
        "badge": "Premium",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1561154464-82e9adf32764?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 15,
        "name": "Men's Cotton Casual Shirt",
        "category": "Fashion",
        "price": 899,
        "oldPrice": 1999,
        "badge": "55% Off",
        "rating": "★★★★☆ (4.4)",
        "image": "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 16,
        "name": "Women's Floral Summer Dress",
        "category": "Fashion",
        "price": 1299,
        "oldPrice": 2499,
        "badge": "Trending",
        "rating": "★★★★☆ (4.6)",
        "image": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 17,
        "name": "Men's Running Sneakers",
        "category": "Fashion",
        "price": 1999,
        "oldPrice": 3999,
        "badge": "Best Seller",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 18,
        "name": "Women's Leather Handbag",
        "category": "Accessories",
        "price": 1799,
        "oldPrice": 3499,
        "badge": "Hot Deal",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 19,
        "name": "Titan Smart Pro AMOLED Watch",
        "category": "Watches",
        "price": 6499,
        "oldPrice": 8999,
        "badge": "Smart Pick",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 20,
        "name": "Nespresso-Style Coffee Maker",
        "category": "Home Decor",
        "price": 4999,
        "oldPrice": 7499,
        "badge": "Kitchen Deal",
        "rating": "★★★★☆ (4.6)",
        "image": "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 21,
        "name": "Philips Air Fryer 4.1L",
        "category": "Home Decor",
        "price": 5999,
        "oldPrice": 8999,
        "badge": "Health Pick",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1648737966636-2fc3a5fffc8a?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 22,
        "name": "Modern Ceramic Dining Set",
        "category": "Home Decor",
        "price": 2499,
        "oldPrice": 4499,
        "badge": "Dining",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1578749556568-bc2c40e68b61?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 23,
        "name": "Lakme Absolute Makeup Combo",
        "category": "Beauty",
        "price": 999,
        "oldPrice": 1899,
        "badge": "Beauty Deal",
        "rating": "★★★★☆ (4.4)",
        "image": "https://images.unsplash.com/photo-1596462502278-27bfdc403348?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 24,
        "name": "Mamaearth Natural Skincare Kit",
        "category": "Beauty",
        "price": 1299,
        "oldPrice": 2199,
        "badge": "Natural",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1556228578-8c89e6adf883?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 25,
        "name": "Cricket Bat & Ball Set",
        "category": "Sports",
        "price": 1499,
        "oldPrice": 2799,
        "badge": "Sports",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1531415074968-036ba1b575da?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 26,
        "name": "Yoga Mat with Carry Strap",
        "category": "Sports",
        "price": 699,
        "oldPrice": 1299,
        "badge": "Fitness",
        "rating": "★★★★☆ (4.6)",
        "image": "https://images.unsplash.com/photo-1592432678016-e910b452f9a2?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 27,
        "name": "Sony PlayStation 5 Digital Edition",
        "category": "Electronics",
        "price": 44990,
        "oldPrice": 49990,
        "badge": "Gaming",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1606813907291-d86efa9b94db?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 28,
        "name": "Canon EOS 200D II DSLR Camera",
        "category": "Electronics",
        "price": 52990,
        "oldPrice": 64995,
        "badge": "Creator Pick",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 29,
        "name": "Kids Educational Learning Tablet",
        "category": "Kids",
        "price": 3499,
        "oldPrice": 5999,
        "badge": "Kids Choice",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1587654780291-39c9404d746b?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 30,
        "name": "Wooden Educational Puzzle Set",
        "category": "Kids",
        "price": 799,
        "oldPrice": 1499,
        "badge": "Learning",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1596461404969-9ae70f2830c1?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 31,
        "name": "Urban Backpack 30L",
        "category": "Accessories",
        "price": 1199,
        "oldPrice": 2499,
        "badge": "Travel",
        "rating": "★★★★☆ (4.6)",
        "image": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 32,
        "name": "Portable Bluetooth Party Speaker",
        "category": "Electronics",
        "price": 2999,
        "oldPrice": 4999,
        "badge": "Party Pick",
        "rating": "★★★★☆ (4.6)",
        "image": "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 33,
        "name": "Classic Slim-Fit Formal Shirt",
        "category": "Fashion",
        "price": 1099,
        "oldPrice": 2299,
        "badge": "Office Wear",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1603252109303-2751441dd157?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 34,
        "name": "Women's Cotton Kurta Set",
        "category": "Fashion",
        "price": 1499,
        "oldPrice": 2999,
        "badge": "Bestseller",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1583391733956-6c78276477e2?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 35,
        "name": "Men's Regular-Fit Denim Jeans",
        "category": "Fashion",
        "price": 1299,
        "oldPrice": 2499,
        "badge": "48% Off",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1542272604-787c3835535d?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 36,
        "name": "Women's High-Waist Denim Jeans",
        "category": "Fashion",
        "price": 1399,
        "oldPrice": 2799,
        "badge": "Trending",
        "rating": "★★★★★ (4.6)",
        "image": "https://images.unsplash.com/photo-1541099649105-f69ad21f3246?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 37,
        "name": "Unisex Cotton Hooded Sweatshirt",
        "category": "Fashion",
        "price": 1199,
        "oldPrice": 2399,
        "badge": "Winter Sale",
        "rating": "★★★★☆ (4.4)",
        "image": "https://images.unsplash.com/photo-1556821840-3a63f95609a7?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 38,
        "name": "Women's Rayon Anarkali Dress",
        "category": "Fashion",
        "price": 1799,
        "oldPrice": 3499,
        "badge": "Festive Pick",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1581044777550-4cfa60707c03?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 39,
        "name": "Men's Printed Cotton T-Shirt",
        "category": "Fashion",
        "price": 499,
        "oldPrice": 999,
        "badge": "50% Off",
        "rating": "★★★★☆ (4.3)",
        "image": "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 40,
        "name": "Women's Cotton Printed Saree",
        "category": "Fashion",
        "price": 1699,
        "oldPrice": 3299,
        "badge": "Traditional",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1610030469983-98e550d6193c?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 41,
        "name": "Men's Winter Puffer Jacket",
        "category": "Fashion",
        "price": 2499,
        "oldPrice": 4999,
        "badge": "Warm & Stylish",
        "rating": "★★★★★ (4.6)",
        "image": "https://images.unsplash.com/photo-1544923246-77307dd654cb?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 42,
        "name": "Women's Sports Joggers",
        "category": "Fashion",
        "price": 899,
        "oldPrice": 1799,
        "badge": "Activewear",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1506629082955-511b1aa562c8?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 43,
        "name": "Men's Linen Summer Shirt",
        "category": "Fashion",
        "price": 999,
        "oldPrice": 1999,
        "badge": "Summer Pick",
        "rating": "★★★★☆ (4.4)",
        "image": "https://images.unsplash.com/photo-1598033129183-c4f50c736f10?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 44,
        "name": "Women's Party Maxi Dress",
        "category": "Fashion",
        "price": 2199,
        "oldPrice": 4199,
        "badge": "Party Wear",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1566479179817-c0b5b4b4b1e5?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 45,
        "name": "Kids Cotton T-Shirt Pack",
        "category": "Fashion",
        "price": 799,
        "oldPrice": 1499,
        "badge": "Kids Value Pack",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 46,
        "name": "Kids Frock & Leggings Set",
        "category": "Fashion",
        "price": 899,
        "oldPrice": 1799,
        "badge": "Cute & Comfy",
        "rating": "★★★★★ (4.6)",
        "image": "https://images.unsplash.com/photo-1471286174890-9c112ffca5b4?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 47,
        "name": "Men's Track Suit Set",
        "category": "Fashion",
        "price": 1499,
        "oldPrice": 2999,
        "badge": "Sportswear",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1552667466-07770ae110d0?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 48,
        "name": "Women's Chiffon Dupatta Set",
        "category": "Fashion",
        "price": 999,
        "oldPrice": 1999,
        "badge": "Ethnic Edit",
        "rating": "★★★★☆ (4.4)",
        "image": "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 49,
        "name": "Men's Polo Neck T-Shirt",
        "category": "Fashion",
        "price": 699,
        "oldPrice": 1299,
        "badge": "Casual",
        "rating": "★★★★☆ (4.5)",
        "image": "https://images.unsplash.com/photo-1586790170083-2f9ceadc732d?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 50,
        "name": "Women's Classic Cardigan",
        "category": "Fashion",
        "price": 1299,
        "oldPrice": 2499,
        "badge": "Cozy Fashion",
        "rating": "★★★★★ (4.6)",
        "image": "https://images.unsplash.com/photo-1434389677669-e08b4cac3105?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 51,
        "name": "Men's Cargo Pants",
        "category": "Fashion",
        "price": 1199,
        "oldPrice": 2299,
        "badge": "Utility Wear",
        "rating": "★★★★☆ (4.4)",
        "image": "https://images.unsplash.com/photo-1517445312882-bc9910d016b7?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 52,
        "name": "Women's Cotton Co-ord Set",
        "category": "Fashion",
        "price": 1599,
        "oldPrice": 3199,
        "badge": "New Arrival",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1485230895905-ec40ba36b9bc?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 53,
        "name": "Zara Men's Textured Overshirt",
        "category": "Fashion",
        "price": 3990,
        "oldPrice": 4990,
        "badge": "Zara",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1603252109303-2751441dd157?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 54,
        "name": "Zara Women's Satin Midi Dress",
        "category": "Fashion",
        "price": 4590,
        "oldPrice": 5990,
        "badge": "Zara",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1566174053879-31528523f8ae?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 55,
        "name": "Zara Women's Tailored Blazer",
        "category": "Fashion",
        "price": 5290,
        "oldPrice": 6990,
        "badge": "Zara",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 56,
        "name": "Zara Men's Relaxed Fit Jeans",
        "category": "Fashion",
        "price": 2990,
        "oldPrice": 3990,
        "badge": "Zara",
        "rating": "★★★★☆ (4.7)",
        "image": "https://images.unsplash.com/photo-1542272604-787c3835535d?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 57,
        "name": "Zara Women's Wide-Leg Trousers",
        "category": "Fashion",
        "price": 3490,
        "oldPrice": 4590,
        "badge": "Zara",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1506629082955-511b1aa562c8?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 58,
        "name": "Zara Men's Linen Shirt",
        "category": "Fashion",
        "price": 2790,
        "oldPrice": 3590,
        "badge": "Zara",
        "rating": "★★★★☆ (4.6)",
        "image": "https://images.unsplash.com/photo-1598033129183-c4f50c736f10?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 59,
        "name": "Zara Women's Ribbed Knit Top",
        "category": "Fashion",
        "price": 2290,
        "oldPrice": 2990,
        "badge": "Zara",
        "rating": "★★★★★ (4.7)",
        "image": "https://images.unsplash.com/photo-1434389677669-e08b4cac3105?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 60,
        "name": "Zara Men's Structured Jacket",
        "category": "Fashion",
        "price": 6990,
        "oldPrice": 8990,
        "badge": "Zara",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1544923246-77307dd654cb?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 61,
        "name": "Zara Women's Floral Jumpsuit",
        "category": "Fashion",
        "price": 4790,
        "oldPrice": 5990,
        "badge": "Zara",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 62,
        "name": "Zara Men's Premium Polo",
        "category": "Fashion",
        "price": 2490,
        "oldPrice": 3290,
        "badge": "Zara",
        "rating": "★★★★☆ (4.6)",
        "image": "https://images.unsplash.com/photo-1586790170083-2f9ceadc732d?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 63,
        "name": "Zara Women's Oversized Shirt",
        "category": "Fashion",
        "price": 3190,
        "oldPrice": 4290,
        "badge": "Zara",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 64,
        "name": "Zara Women's Linen Co-ord Set",
        "category": "Fashion",
        "price": 5490,
        "oldPrice": 6990,
        "badge": "Zara",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1485230895905-ec40ba36b9bc?auto=format&fit=crop&w=600&q=80",
    },
)
PRODUCTS_BY_ID = {product["id"]: product for product in PRODUCTS}
COUPON_DISCOUNTS = {"RB10": 10}


class OrderValidationError(ValueError):
    pass


def initialize_database(database_path=DATABASE_PATH):
    with closing(sqlite3.connect(database_path)) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_ref TEXT NOT NULL UNIQUE,
                    items_json TEXT NOT NULL,
                    subtotal INTEGER NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
                    discount INTEGER NOT NULL DEFAULT 0 CHECK (discount >= 0),
                    coupon_code TEXT,
                    total INTEGER NOT NULL CHECK (total > 0),
                    created_at TEXT NOT NULL
                )
                """
            )
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(orders)")
            }
            if "subtotal" not in columns:
                connection.execute(
                    "ALTER TABLE orders ADD COLUMN subtotal INTEGER NOT NULL DEFAULT 0"
                )
            if "discount" not in columns:
                connection.execute(
                    "ALTER TABLE orders ADD COLUMN discount INTEGER NOT NULL DEFAULT 0"
                )
            if "coupon_code" not in columns:
                connection.execute("ALTER TABLE orders ADD COLUMN coupon_code TEXT")
            connection.execute("UPDATE orders SET subtotal = total WHERE subtotal = 0")


def create_order(items, database_path=DATABASE_PATH, coupon_code=None):
    if not isinstance(items, list) or not items or len(items) > 50:
        raise OrderValidationError("Add between 1 and 50 different products to your order.")

    if coupon_code is None or coupon_code == "":
        normalized_coupon = None
    elif isinstance(coupon_code, str):
        normalized_coupon = coupon_code.strip().upper()
        if normalized_coupon not in COUPON_DISCOUNTS:
            raise OrderValidationError("This coupon code is not valid.")
    else:
        raise OrderValidationError("Coupon code must be text.")

    order_lines = []
    seen_product_ids = set()
    subtotal = 0

    for item in items:
        if not isinstance(item, dict):
            raise OrderValidationError("Each order item must include a product and quantity.")

        product_id = item.get("productId")
        quantity = item.get("quantity")
        if (
            isinstance(product_id, bool)
            or not isinstance(product_id, int)
            or product_id not in PRODUCTS_BY_ID
        ):
            raise OrderValidationError("An order contains an unknown product.")
        if product_id in seen_product_ids:
            raise OrderValidationError("Each product can only appear once in an order.")
        if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= 99:
            raise OrderValidationError("Product quantities must be whole numbers from 1 to 99.")

        seen_product_ids.add(product_id)
        product = PRODUCTS_BY_ID[product_id]
        line_total = product["price"] * quantity
        subtotal += line_total
        order_lines.append(
            {
                "productId": product_id,
                "name": product["name"],
                "quantity": quantity,
                "unitPrice": product["price"],
                "lineTotal": line_total,
            }
        )

    discount = 0
    if normalized_coupon:
        discount = subtotal * COUPON_DISCOUNTS[normalized_coupon] // 100
    total = subtotal - discount

    order_ref = secrets.token_hex(6).upper()
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(sqlite3.connect(database_path)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO orders (
                    order_ref, items_json, subtotal, discount, coupon_code, total, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_ref,
                    json.dumps(order_lines),
                    subtotal,
                    discount,
                    normalized_coupon,
                    total,
                    created_at,
                ),
            )

    return {
        "orderRef": order_ref,
        "subtotal": subtotal,
        "discount": discount,
        "couponCode": normalized_coupon,
        "total": total,
        "createdAt": created_at,
    }


class StoreRequestHandler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/products":
            self.send_json(200, {"products": PRODUCTS})
            return
        if path in ("/", "/index.html"):
            page = (BASE_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return
        self.send_json(404, {"error": "Not found."})

    def do_POST(self):
        if urlparse(self.path).path != "/api/orders":
            self.send_json(404, {"error": "Not found."})
            return

        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Send the order as JSON."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid request length."})
            return
        if not 0 < content_length <= MAX_REQUEST_BYTES:
            self.send_json(413, {"error": "Order request is empty or too large."})
            return

        try:
            payload = json.loads(self.rfile.read(content_length))
            if not isinstance(payload, dict):
                raise OrderValidationError("Order details must be a JSON object.")
            result = create_order(
                payload.get("items"),
                DATABASE_PATH,
                payload.get("couponCode"),
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"error": "Order details must contain valid JSON."})
            return
        except OrderValidationError as error:
            self.send_json(400, {"error": str(error)})
            return
        except sqlite3.Error:
            logging.exception("Could not save an order")
            self.send_json(500, {"error": "The order could not be saved. Please try again."})
            return

        self.send_json(201, result)


def main():
    initialize_database()
    host = os.environ.get("RBVERMAS_HOST", "127.0.0.1")
    port = int(os.environ.get("RBVERMAS_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), StoreRequestHandler)
    print(f"RB Verma's store is running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping RB Verma's store.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
