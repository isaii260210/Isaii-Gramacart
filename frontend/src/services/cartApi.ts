import { apiClient } from "./apiClient";
import type { CartResponse } from "../types/cart";

export async function fetchCart(pincode?: string): Promise<CartResponse> {
  const { data } = await apiClient.get<CartResponse>("/cart", {
    params: { pincode: pincode || undefined },
  });
  return data;
}

export async function addCartItem(
  listingId: string,
  quantity: number,
  pincode?: string
): Promise<CartResponse> {
  const { data } = await apiClient.post<CartResponse>(
    "/cart/items",
    { listing_id: listingId, quantity },
    { params: { pincode: pincode || undefined } }
  );
  return data;
}

export async function updateCartItem(
  cartItemId: string,
  quantity: number,
  pincode?: string
): Promise<CartResponse> {
  const { data } = await apiClient.patch<CartResponse>(
    `/cart/items/${cartItemId}`,
    { quantity },
    { params: { pincode: pincode || undefined } }
  );
  return data;
}

export async function removeCartItem(cartItemId: string, pincode?: string): Promise<CartResponse> {
  const { data } = await apiClient.delete<CartResponse>(`/cart/items/${cartItemId}`, {
    params: { pincode: pincode || undefined },
  });
  return data;
}

export async function clearCart(): Promise<CartResponse> {
  const { data } = await apiClient.delete<CartResponse>("/cart");
  return data;
}
