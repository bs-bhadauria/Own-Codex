import React from 'react';
import { Link } from 'react-router-dom';
import styled from 'styled-components';

const Navbar = ({ isLoggedIn }) => {
  return (
    <NavContainer>
      <Link to="/">Home</Link>
      {!isLoggedIn ? (
        <Link to="/login">Login</Link>
      ) : (
        <span>Welcome, User!</span>
      )}
    </NavContainer>
  );
};

const NavContainer = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem;
  background-color: #333;
  color: white;

  a {
    color: white;
    text-decoration: none;
    margin-right: 1rem;
  }
`;

export default Navbar;