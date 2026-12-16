'use strict';

const crypto = require('node:crypto');
const { promisify } = require('node:util');
const scrypt = promisify(crypto.scrypt);
const KEY_LEN = 64;

async function hashPassword(password) {
  const salt = crypto.randomBytes(16);
  const derived = await scrypt(password, salt, KEY_LEN);
  return `scrypt:${salt.toString('hex')}:${derived.toString('hex')}`;
}

async function verifyPassword(password, encoded) {
  try {
    const parts = String(encoded || '').split(':');
    if (parts.length !== 3 || parts[0] !== 'scrypt') return false;
    const salt = Buffer.from(parts[1], 'hex');
    const expected = Buffer.from(parts[2], 'hex');
    if (salt.length !== 16 || expected.length !== KEY_LEN) return false;
    const actual = await scrypt(password, salt, KEY_LEN);
    return crypto.timingSafeEqual(actual, expected);
  } catch {
    return false;
  }
}

// Fixed valid hash used to equalise timing when a username does not exist.
const DUMMY_HASH = (() => {
  const salt = Buffer.alloc(16, 7);
  const derived = crypto.scryptSync('timing-equaliser-placeholder', salt, KEY_LEN);
  return `scrypt:${salt.toString('hex')}:${derived.toString('hex')}`;
})();

module.exports = { hashPassword, verifyPassword, DUMMY_HASH };
