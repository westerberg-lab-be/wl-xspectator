#pragma once

// Whole numbers in the messages' byte order, least byte first, whatever the machine's own.

#include <cstddef>
#include <cstdint>
#include <type_traits>

namespace xspectator {

template <class T>
void put(std::byte* p, T value) noexcept {
  const auto u = static_cast<std::make_unsigned_t<T>>(value);
  for (std::size_t i = 0; i < sizeof(T); ++i) p[i] = static_cast<std::byte>(static_cast<std::uint8_t>(u >> (8 * i)));
}

template <class T>
T get(const std::byte* p) noexcept {
  using U = std::make_unsigned_t<T>;
  U u = 0;
  for (std::size_t i = 0; i < sizeof(T); ++i)
    u = static_cast<U>(u | (static_cast<U>(std::to_integer<std::uint8_t>(p[i])) << (8 * i)));
  return static_cast<T>(u);
}

}  // namespace xspectator
