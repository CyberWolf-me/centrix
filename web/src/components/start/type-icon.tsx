import {
  Car,
  Croissant,
  CupSoda,
  Pill,
  Printer,
  Sandwich,
  Scissors,
  ShoppingBasket,
  Smartphone,
  Soup,
  Store,
  ToyBrick,
  UtensilsCrossed,
  type LucideIcon,
} from 'lucide-react'
import { createElement } from 'react'

const ICONS: Record<string, LucideIcon> = {
  bakery: Croissant,
  barber_beauty: Scissors,
  cafe: UtensilsCrossed,
  canteen: Soup,
  car_wash: Car,
  coffee_to_go: CupSoda,
  fast_food: Sandwich,
  grocery: ShoppingBasket,
  kids_club: ToyBrick,
  pharmacy: Pill,
  phone_shop: Smartphone,
  stationery_copy: Printer,
}

/** The picture for a kind of business, by its key; a shop front for anything new. */
export function TypeIcon({ type, className }: { type: string; className?: string }) {
  return createElement(ICONS[type] ?? Store, { className, 'aria-hidden': true })
}
