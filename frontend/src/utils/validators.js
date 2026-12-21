export const validateEmail = (email) => {
  const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return re.test(String(email).toLowerCase());
};

// The server's rule (utils/passwordPolicy.js, DEC-097) also refuses common passwords; this is the quick length check
export const PASSWORD_MIN = 15;
export const validatePassword = (password) => {
  return [...(password || "").trim()].length >= PASSWORD_MIN;
};
