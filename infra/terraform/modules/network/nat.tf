resource "aws_eip" "nat" {
  domain = "vpc"

  tags = {
    Name = "opsdesk-nat-eip"
  }
}

resource "aws_nat_gateway" "main" {
  allocation_id     = aws_eip.nat.id
  subnet_id         = aws_subnet.public["a"].id
  connectivity_type = "public"

  depends_on = [aws_internet_gateway.main]

  tags = {
    Name = "opsdesk-nat"
  }
}