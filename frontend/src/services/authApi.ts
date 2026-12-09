import { apiClient } from "./apiClient";
import type { AuthMe, CreateAddressInput, RegisterProfileInput, UserAddress } from "../types/auth";

export async function registerProfile(payload: RegisterProfileInput): Promise<AuthMe> {
  const { data } = await apiClient.post<AuthMe>("/auth/register-profile", payload);
  return data;
}

export async function fetchAuthMe(): Promise<AuthMe> {
  const { data } = await apiClient.get<AuthMe>("/auth/me");
  return data;
}

export async function fetchMyAddresses(): Promise<UserAddress[]> {
  const { data } = await apiClient.get<UserAddress[]>("/users/me/addresses");
  return data;
}

export async function createMyAddress(payload: CreateAddressInput): Promise<UserAddress> {
  const { data } = await apiClient.post<UserAddress>("/users/me/addresses", payload);
  return data;
}

export async function deleteMyAddress(addressId: string): Promise<void> {
  await apiClient.delete(`/users/me/addresses/${addressId}`);
}
